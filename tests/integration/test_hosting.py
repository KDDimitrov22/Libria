"""Verify the hosted WSGI boundary without contacting ngrok or a database."""
import re

import pytest
from waitress.proxy_headers import proxy_headers_middleware

from config import Config, ProductionConfig
from scripts.hosting import hosted_app, loopback, public_host, server_options


@pytest.fixture
def hosted(monkeypatch):
    for settings in (Config, ProductionConfig):
        monkeypatch.setattr(settings, "SECRET_KEY", "a" * 48)
        monkeypatch.setattr(settings, "SQLALCHEMY_DATABASE_URI",
                            "postgresql+psycopg://localhost/test")

    def client(host):
        app = hosted_app(host)
        options = server_options(app, bool(host))
        options.pop("max_request_body_size")
        options["clear_untrusted"] = options.pop("clear_untrusted_proxy_headers")
        app.wsgi_app = proxy_headers_middleware(app.wsgi_app, **options)
        assert not app.debug and not app.testing
        return app.test_client()
    return client


def test_public_https_form_and_transport(hosted):
    host = "reader.example.org"
    client = hosted(host)
    headers = {"Host": host, "X-Forwarded-Proto": "https"}
    response = client.get("/auth/login", headers=headers)
    assert response.status_code == 200 and b"csrf_token" in response.data
    cookie = response.headers["Set-Cookie"]
    assert all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=Lax"))
    assert client.post("/auth/login", headers=headers).status_code == 400
    token = re.search(rb'name="csrf_token"[^>]+value="([^"]+)"', response.data)[1].decode()
    assert client.post("/auth/login", headers=headers, data={"csrf_token": token}).status_code == 400
    valid = client.post("/auth/login", headers={**headers, "Referer": "https://" + host + "/auth/login"},
                        data={"csrf_token": token})
    assert valid.status_code == 200
    redirect = client.get("/books?q=test", headers={"Host": host + ":80"})
    assert redirect.status_code == 308 and redirect.location == "https://" + host + "/books?q=test"
    assert client.get("/health", headers=headers,
                      environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code == 308
    assert client.get("/health", headers={"Host": "invalid.example",
                      "X-Forwarded-Host": host, "X-Forwarded-Proto": "https"}).status_code == 400


def test_local_http_and_host_restriction(hosted):
    client = hosted(None)
    response = client.get("/auth/login", headers={"X-Forwarded-Proto": "https"})
    assert response.status_code == 200 and "Secure" not in response.headers["Set-Cookie"]
    assert client.get("/health", headers={"Host": "invalid.example"}).status_code == 400


def test_deployment_settings():
    assert public_host("https://Reader.example.org/") == "reader.example.org"
    for origin in ("", "http://reader.example.org", "https://user@reader.example.org",
                   "https://reader.example.org:5000", "https://reader.example.org/books"):
        with pytest.raises(ValueError):
            public_host(origin)
    assert all(loopback(value) for value in ("localhost", "127.0.0.1", "::1"))
    assert not any(loopback(value) for value in ("*", "::", "0.0.0.0", "192.0.2.1"))
