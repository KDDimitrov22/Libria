
from __future__ import annotations

import logging
import os
from typing import Any

from flask import Flask

from config import config_by_name
from config.database import init_database_extensions
from controllers import register_blueprints
from extensions import csrf, login_manager


def create_app(config_name: str | None = None, **overrides: Any) -> Flask:
    """Create and configure a Libria Flask application instance.

    ``config_name`` selects a configuration from ``config.config_by_name``.
    Tests can supply configuration overrides without relying on environment
    variables.
    """
    selected_config = config_name or os.getenv("FLASK_ENV", "development")
    try:
        configuration = config_by_name[selected_config]
    except KeyError as exc:
        valid_names = ", ".join(sorted(config_by_name))
        raise ValueError(f"Unknown Flask configuration '{selected_config}'. Use one of: {valid_names}.") from exc

    configuration.validate()
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(configuration)
    app.config.update(overrides)

    os.makedirs(app.instance_path, exist_ok=True)
    _configure_logging(app)
    init_database_extensions(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"
    register_blueprints(app)

    return app


def _configure_logging(app: Flask) -> None:
    """Configure a predictable application logger without duplicate handlers."""
    if app.testing or app.logger.handlers:
        return

    app.logger.setLevel(app.config["LOG_LEVEL"])
    app.logger.propagate = False


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
