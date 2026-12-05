"""Shared pytest fixtures."""

from __future__ import annotations

import pytest

from app import create_app
from extensions import db


@pytest.fixture()
def app():
    """Create an isolated in-memory application and schema."""
    application = create_app(
        "testing",
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_ENGINE_OPTIONS={},
    )
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    """Provide Flask's test client."""
    return app.test_client()
