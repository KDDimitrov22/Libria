"""Functional tests for the first Phase 2 authentication slice."""

from __future__ import annotations

from extensions import db
from models import User


def register(client, **overrides):
    """Submit a valid registration request with optional field overrides."""
    payload = {
        "username": "bookworm",
        "email": "reader@example.com",
        "password": "reading-is-a-lifelong-joy",
        "confirm_password": "reading-is-a-lifelong-joy",
    }
    payload.update(overrides)
    return client.post("/auth/register", data=payload, follow_redirects=True)


def test_reader_can_register_and_access_dashboard(client, app):
    response = register(client)

    assert response.status_code == 200
    assert b"Welcome, bookworm." in response.data
    with app.app_context():
        user = db.session.query(User).filter_by(email="reader@example.com").one()
        assert user.check_password("reading-is-a-lifelong-joy")


def test_duplicate_registration_is_rejected(client):
    register(client)
    client.post("/auth/logout", data={}, follow_redirects=True)

    response = register(client, username="different", email="reader@example.com")

    assert response.status_code == 200
    assert b"already registered" in response.data


def test_registration_requires_csrf_when_web_protection_is_enabled(app, client):
    app.config["WTF_CSRF_ENABLED"] = True
    response = register(client)
    assert response.status_code == 400
    assert db.session.query(User).count() == 0


def test_registration_shows_validation_errors_without_creating_an_account(client, app):
    response = register(client, username="x", email="not-an-email", password="short", confirm_password="short")

    assert response.status_code == 200
    assert b"Enter a valid email address." in response.data
    assert b"Username must be" in response.data
    with app.app_context():
        assert db.session.query(User).count() == 0


def test_login_requires_valid_credentials_and_rejects_external_redirect(client):
    register(client)
    client.post("/auth/logout", data={}, follow_redirects=True)

    invalid = client.post(
        "/auth/login",
        data={"email": "reader@example.com", "password": "incorrect-password"},
        follow_redirects=True,
    )
    assert b"Invalid email address or password." in invalid.data

    unsafe_redirect = client.post(
        "/auth/login?next=https://malicious.example",
        data={"email": "reader@example.com", "password": "reading-is-a-lifelong-joy"},
    )
    assert unsafe_redirect.status_code == 400


def test_profile_is_protected_and_can_be_updated(client, app):
    protected = client.get("/auth/profile")
    assert protected.status_code == 302

    register(client)
    response = client.post(
        "/auth/profile",
        data={"first_name": "Ada", "last_name": "Reader", "bio": "I enjoy speculative fiction."},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Your profile has been updated." in response.data
    with app.app_context():
        user = db.session.query(User).filter_by(email="reader@example.com").one()
        assert (user.first_name, user.last_name, user.bio) == (
            "Ada", "Reader", "I enjoy speculative fiction.",
        )
