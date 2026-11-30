"""Database and migration extension configuration."""

from __future__ import annotations

from flask import Flask
from flask_migrate import Migrate

import extensions
from extensions import db


def init_database_extensions(app: Flask) -> None:
    """Attach SQLAlchemy and Alembic integration to ``app``.

    Importing models here makes their metadata visible to Alembic's migration
    autogeneration without controllers needing to import model modules.
    """
    app.config.from_mapping(SQLALCHEMY_ECHO=app.config.get("SQLALCHEMY_ECHO", False))
    db.init_app(app)
    extensions.migrate = Migrate(app, db, compare_type=True)

    # pylint: disable=unused-import,import-outside-toplevel
    import models  # noqa: F401
