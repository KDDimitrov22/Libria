"""Foreground Windows host. The stop command uses a checkout-specific kernel event."""
import hashlib
import json
import os
from contextlib import ExitStack, contextmanager
from http.client import HTTPConnection
from importlib.util import find_spec
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from uuid import uuid4

import pywintypes
import win32api
import win32con
import win32event
import win32job
import win32process
import winerror


ROOT = Path(__file__).resolve().parents[1]
EVENT = "Local\\Libria-" + hashlib.sha256(os.fsencode(str(ROOT).casefold())).hexdigest()
ADDRESS = ("127.0.0.1", 5000)


def stop():
    try:
        event = win32event.OpenEvent(win32event.EVENT_MODIFY_STATE, False, EVENT)
    except pywintypes.error as exc:
        if exc.winerror == winerror.ERROR_FILE_NOT_FOUND:
            print("No Libria host is running for this checkout.")
            return
        raise
    done = win32event.OpenEvent(win32con.SYNCHRONIZE, False, EVENT + "-done")
    win32event.SetEvent(event)
    print("Stopping Libria. Active requests have up to two minutes to finish.", flush=True)
    if win32event.WaitForSingleObject(done, 160000) != win32event.WAIT_OBJECT_0:
        raise RuntimeError("The host did not acknowledge shutdown. Check the hosting terminal.")


@contextmanager
def tunnel(executable, host):
    """Attach the suspended child to a kill-on-close job before it can connect."""
    job = win32job.CreateJobObject(None, "Local\\Libria-tunnel-" + uuid4().hex)
    limits = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limits)
    args = [executable, "http", "http://127.0.0.1:5000", "--url", "https://" + host,
            "--inspect=false", "--log=stdout", "--log-level=info"]
    env = {k: v for k, v in os.environ.items() if k.upper() not in {"DATABASE_URL", "SECRET_KEY"}}
    process, thread, pid, _ = win32process.CreateProcess(
        executable, subprocess.list2cmdline(args), None, None, False,
        win32con.CREATE_SUSPENDED | subprocess.CREATE_NEW_PROCESS_GROUP, env, str(ROOT),
        win32process.STARTUPINFO(),
    )
    try:
        win32job.AssignProcessToJobObject(job, process)
        win32process.ResumeThread(thread)
        yield process
    finally:
        if win32event.WaitForSingleObject(process, 0) == win32event.WAIT_TIMEOUT:
            try:
                os.kill(pid, signal.CTRL_BREAK_EVENT)
            except OSError:
                pass
            if win32event.WaitForSingleObject(process, 5000) == win32event.WAIT_TIMEOUT:
                win32api.TerminateProcess(process, 1)
        job.Close()


@contextmanager
def serving(app, host):
    from waitress import create_server, wasyncore
    from scripts.hosting import server_options

    channels = {}
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind(ADDRESS)
        server = create_server(app, sockets=[listener], map=channels, **server_options(app, bool(host)))
        closing = threading.Event()

        def pump():
            try:
                while not closing.is_set():
                    wasyncore.loop(timeout=.2, count=1, map=channels)
                server.accepting = False
                deadline = time.monotonic() + 120
                while any(c.requests or c.writable() for c in server.active_channels.values()):
                    if time.monotonic() >= deadline:
                        print("Request drain timeout reached.", flush=True)
                        break
                    wasyncore.loop(timeout=.2, count=1, map=channels)
            finally:
                server.task_dispatcher.shutdown()
                wasyncore.close_all(channels)

        worker = threading.Thread(target=pump, name="Waitress")
        worker.start()
        try:
            conn = HTTPConnection(*ADDRESS, timeout=15)
            headers = {"Host": host, "X-Forwarded-Proto": "https"} if host else {}
            try:
                for path in ("/health", "/books"):
                    conn.request("GET", path, headers=headers)
                    response = conn.getresponse()
                    body = response.read()
                    if response.status != 200 or (path == "/health" and json.loads(body)["service"] != "libria"):
                        raise RuntimeError(f"Local readiness check failed for {path} (HTTP {response.status}).")
            finally:
                conn.close()
            yield worker
        finally:
            closing.set()
            worker.join()


def run(public):
    from scripts.hosting import check_database, hosted_app, public_host

    host = public_host(os.getenv("LIBRIA_PUBLIC_URL", "")) if public else None
    executable = None
    if public:
        executable = shutil.which("ngrok.exe")
        if not executable:
            raise RuntimeError("ngrok.exe is missing from PATH. See docs/local_deployment.md.")
        if input(f"Publish Libria at https://{host}? Type PUBLISH to continue: ").strip() != "PUBLISH":
            print("Public hosting cancelled.")
            return
    # Creating the stop event also prevents concurrent launchers for this checkout.
    event = win32event.CreateEvent(None, True, False, EVENT)
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        raise RuntimeError("This checkout already has a host. Run scripts\\stop_libria.bat first.")
    done = win32event.CreateEvent(None, True, False, EVENT + "-done")
    win32event.ResetEvent(done)
    try:
        modules = ["waitress", "psycopg", "sklearn", "pandas", "numpy", "scipy",
                   "cv2", "PIL", "paddle", "paddleocr", "zxingcpp"]
        missing = [name for name in modules if find_spec(name) is None]
        if missing:
            raise RuntimeError("Missing runtime modules: " + ", ".join(missing) +
                               ". Install requirements.txt and requirements-recognition.txt.")
        cache = ROOT / "instance" / "paddlex"
        if cache.is_dir():
            os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(cache))
        app = hosted_app(host)
        check_database(app)
        with ExitStack() as stack:
            worker = stack.enter_context(serving(app, host))
            print("PostgreSQL, Waitress and catalogue checks passed on 127.0.0.1:5000.", flush=True)
            process = None
            if host and win32event.WaitForSingleObject(event, 0) == win32event.WAIT_TIMEOUT:
                process = stack.enter_context(tunnel(executable, host))
                print("Starting ngrok. Check its connection status below.", flush=True)
            while win32event.WaitForSingleObject(event, 500) == win32event.WAIT_TIMEOUT:
                if not worker.is_alive():
                    raise RuntimeError("Waitress stopped unexpectedly.")
                if process and win32event.WaitForSingleObject(process, 0) == win32event.WAIT_OBJECT_0:
                    raise RuntimeError("ngrok exited. Check its message, agent credentials and assigned domain.")
    finally:
        win32event.SetEvent(done)
        event.Close()


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["stop"]:
            stop()
        elif sys.argv[1:] in (["local"], ["public"]):
            run(sys.argv[1] == "public")
        else:
            sys.exit("Use start_libria.bat, start_public.bat or stop_libria.bat.")
    except KeyboardInterrupt:
        print("Libria stopped.")
    except (RuntimeError, ValueError, OSError, EOFError, ImportError, pywintypes.error) as exc:
        sys.exit(f"Hosting error: {exc}")
