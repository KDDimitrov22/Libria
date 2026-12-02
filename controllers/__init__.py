"""HTTP controller registration."""

from __future__ import annotations

from flask import Flask

from controllers.auth_controller import auth_bp
from controllers.book_controller import book_bp
from controllers.main_controller import main_bp
from controllers.recognition_controller import recognition_bp


def register_blueprints(app: Flask) -> None:
    """Register HTTP controllers in one predictable location."""
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(book_bp)
    app.register_blueprint(recognition_bp)
