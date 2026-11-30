"""Explicit user genre preferences."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.mixins import TimestampMixin

if TYPE_CHECKING:
    from models.genre import Genre
    from models.user import User


class UserGenrePreference(TimestampMixin, db.Model):
    """A weighted genre preference supplied by a user or personalization logic."""

    __tablename__ = "user_genre_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", "genre_id", name="uq_user_genre_preferences_user_genre"),
        CheckConstraint("weight >= 0 AND weight <= 1", name="ck_user_genre_preferences_weight"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    genre_id: Mapped[int] = mapped_column(ForeignKey("genres.id", ondelete="CASCADE"), index=True, nullable=False)
    weight: Mapped[float] = mapped_column(default=1.0, nullable=False)
    is_explicit: Mapped[bool] = mapped_column(default=True, nullable=False)

    user: Mapped["User"] = relationship(back_populates="genre_preferences")
    genre: Mapped["Genre"] = relationship(back_populates="user_preferences")
