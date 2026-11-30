"""Framework extension instances shared by the application modules."""

from __future__ import annotations

from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class used by every SQLAlchemy model."""


db = SQLAlchemy(model_class=Base)
migrate = None  # Set by config.database to keep extension ownership explicit.
login_manager = LoginManager()
csrf = CSRFProtect()


@login_manager.user_loader
def load_user(user_id: str):
    """Resolve a logged-in session identifier to its account.

    The local import prevents an extensions/models circular import during
    application startup.
    """
    try:
        from models.user import User

        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None
