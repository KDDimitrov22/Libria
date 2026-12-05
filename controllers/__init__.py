"""HTTP controller registration."""

from __future__ import annotations

from flask import Flask

from controllers.auth_controller import auth_bp
from controllers.api import api
from controllers.book_controller import book_bp
from controllers.main_controller import main_bp
from controllers.recognition_controller import recognition_bp
from controllers.reader_controller import reader_bp
from controllers.admin_controller import admin_bp
from controllers.recommendation_controller import recommendation_bp
from controllers.progression_controller import journal_bp


def register_blueprints(app: Flask) -> None:
    """Register HTTP controllers in one predictable location."""
    app.register_blueprint(main_bp)
    app.register_blueprint(api)
    app.register_blueprint(journal_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(book_bp)
    app.register_blueprint(recognition_bp)
    app.register_blueprint(reader_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(recommendation_bp)
