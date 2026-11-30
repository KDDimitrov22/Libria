"""Genre catalogue model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.mixins import TimestampMixin

if TYPE_CHECKING:
    from models.book import Book
    from models.user_genre_preference import UserGenrePreference


class Genre(TimestampMixin, db.Model):
    """A genre, optionally nested under another genre as its subgenre."""

    __tablename__ = "genres"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("genres.id", ondelete="SET NULL"), index=True)

    parent: Mapped["Genre | None"] = relationship(remote_side="Genre.id", back_populates="children")
    children: Mapped[list["Genre"]] = relationship(back_populates="parent")
    books: Mapped[list["Book"]] = relationship(secondary="book_genres", back_populates="genres")
    user_preferences: Mapped[list["UserGenrePreference"]] = relationship(back_populates="genre", cascade="all, delete-orphan")
