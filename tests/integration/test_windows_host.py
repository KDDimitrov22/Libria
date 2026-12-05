"""Verify Windows child ownership without starting a tunnel."""
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows process management")


def test_owned_child_stops_with_host(tmp_path, monkeypatch):
    import win32event
    from scripts import windows_host

    monkeypatch.setattr(windows_host, "ROOT", tmp_path)
    # Python interprets the first ngrok argument as a local script filename.
    (tmp_path / "http").write_text(
        "import time\nfrom pathlib import Path\nPath('ready').touch()\ntime.sleep(30)\n"
    )
    with windows_host.tunnel(sys.executable, "reader.example.org") as process:
        deadline = time.monotonic() + 10
        while not (tmp_path / "ready").exists() and time.monotonic() < deadline:
            time.sleep(.1)
        assert (tmp_path / "ready").exists()
    assert win32event.WaitForSingleObject(process, 5000) == win32event.WAIT_OBJECT_0
