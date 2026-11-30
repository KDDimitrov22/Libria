"""User and authorization models."""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING

from flask_login import UserMixin
from sqlalchemy import Boolean, Enum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from models.mixins import TimestampMixin

if TYPE_CHECKING:
    from models.book_recognition_history import BookRecognitionHistory
    from models.favorite import Favorite
    from models.rating import Rating
    from models.reading_history import ReadingHistory
    from models.recommendation import RecommendationHistory
    from models.user_genre_preference import UserGenrePreference


class Role(enum.Enum):
    """Supported access levels."""

    USER = "user"
    ADMIN = "admin"


class User(UserMixin, TimestampMixin, db.Model):
    """An account that can interact with books and receive recommendations."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str | None] = mapped_column(String(100))
    bio: Mapped[str | None] = mapped_column(String(1000))
    role: Mapped[Role] = mapped_column(Enum(Role, name="user_role"), default=Role.USER, nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    ratings: Mapped[list["Rating"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    favorites: Mapped[list["Favorite"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    reading_history: Mapped[list["ReadingHistory"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    genre_preferences: Mapped[list["UserGenrePreference"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    recommendations: Mapped[list["RecommendationHistory"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    recognition_history: Mapped[list["BookRecognitionHistory"]] = relationship(back_populates="user", cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        """Hash and store a plaintext password; never persist plaintext."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Return whether ``password`` matches the stored password hash."""
        return check_password_hash(self.password_hash, password)
