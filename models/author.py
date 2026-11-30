"""Author catalogue model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.mixins import TimestampMixin

if TYPE_CHECKING:
    from models.book import Book


class Author(TimestampMixin, db.Model):
    """A book author; books and authors have a many-to-many relationship."""

    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    biography: Mapped[str | None] = mapped_column(Text)
    external_reference: Mapped[str | None] = mapped_column(String(255), unique=True)

    books: Mapped[list["Book"]] = relationship(secondary="book_authors", back_populates="authors")
