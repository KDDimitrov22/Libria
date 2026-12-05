"""Transport policy and read-only preflight for the Windows Waitress launcher."""
import ipaddress
import re
from urllib.parse import urlsplit

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.wrappers import Request, Response

from app import create_app
from config import Config
from extensions import db


def public_host(origin: str) -> str:
    parts = urlsplit(origin)
    host = parts.netloc.lower()
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if (parts.scheme != "https" or parts.path not in ("", "/") or parts.query
            or parts.fragment or not re.fullmatch(rf"{label}(?:\.{label})+", host)):
        raise ValueError("Set LIBRIA_PUBLIC_URL to your assigned HTTPS origin without a port or path.")
    return host


def loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def check_database(app):
    with app.app_context():
        try:
            row = db.session.execute(text(
                "SELECT host(inet_server_addr()), current_setting('listen_addresses')"
            )).one()
            if not all(loopback(entry.strip()) for entry in [row[0], *row[1].split(",")]):
                raise RuntimeError("PostgreSQL must listen on loopback only. "
                                   "Set listen_addresses and restart it as described in docs/local_deployment.md.")
        except SQLAlchemyError:
            raise RuntimeError("PostgreSQL connection failed. Check its service, port and DATABASE_URL.") from None


def hosted_app(host: str | None):
    Config.validate()
    if len(Config.SECRET_KEY) < 32 or Config.SECRET_KEY == "replace-with-a-long-random-secret":
        raise RuntimeError("Set a unique random SECRET_KEY of at least 32 characters in .env.")
    url = make_url(Config.SQLALCHEMY_DATABASE_URI)
    if url.get_backend_name() != "postgresql" or not loopback(url.host or ""):
        raise RuntimeError("DATABASE_URL must specify a local PostgreSQL host.")
    public = host is not None
    app = create_app(
        "production", DEBUG=False, TESTING=False, WTF_CSRF_ENABLED=True,
        TRUSTED_HOSTS=[host] if public else ["localhost", "127.0.0.1"],
        SESSION_COOKIE_SECURE=public, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        REMEMBER_COOKIE_SECURE=public, REMEMBER_COOKIE_HTTPONLY=True, REMEMBER_COOKIE_SAMESITE="Lax",
        SQLALCHEMY_ENGINE_OPTIONS={**Config.SQLALCHEMY_ENGINE_OPTIONS, "connect_args": {"connect_timeout": 5}},
    )
    if public:
        original = app.wsgi_app

        def https_only(environ, start_response):
            request = Request(environ)
            port = 443 if request.is_secure else 80
            if environ.get("HTTP_HOST", "").lower() not in {host, f"{host}:{port}"}:
                return Response("Invalid host", status=400)(environ, start_response)
            if not request.is_secure:
                response = Response(status=308)
                response.headers["Location"] = urlsplit(request.url)._replace(scheme="https", netloc=host).geturl()
                return response(environ, start_response)
            return original(environ, start_response)

        app.wsgi_app = https_only
    return app


def server_options(app, public: bool) -> dict:
    options = dict(clear_untrusted_proxy_headers=True, max_request_body_size=app.config["MAX_CONTENT_LENGTH"])
    if public:
        options.update(trusted_proxy="127.0.0.1", trusted_proxy_count=1,
                       trusted_proxy_headers={"x-forwarded-proto"})
    return options
