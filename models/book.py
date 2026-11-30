"""Book catalogue models and association tables."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, String, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.mixins import TimestampMixin

if TYPE_CHECKING:
    from models.author import Author
    from models.favorite import Favorite
    from models.genre import Genre
    from models.rating import Rating
    from models.reading_history import ReadingHistory
    from models.recommendation import RecommendationHistory


book_authors = Table(
    "book_authors",
    db.metadata,
    Column("book_id", ForeignKey("books.id", ondelete="CASCADE"), primary_key=True),
    Column("author_id", ForeignKey("authors.id", ondelete="CASCADE"), primary_key=True),
)

book_genres = Table(
    "book_genres",
    db.metadata,
    Column("book_id", ForeignKey("books.id", ondelete="CASCADE"), primary_key=True),
    Column("genre_id", ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True),
)


class Book(TimestampMixin, db.Model):
    """A book in Libria's searchable catalogue."""

    __tablename__ = "books"
    __table_args__ = (
        CheckConstraint("publication_year IS NULL OR publication_year > 0", name="ck_books_publication_year"),
        CheckConstraint("average_rating >= 0 AND average_rating <= 5", name="ck_books_average_rating"),
        CheckConstraint("rating_count >= 0", name="ck_books_rating_count"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(500), index=True, nullable=False)
    isbn: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    publication_year: Mapped[int | None] = mapped_column(Integer, index=True)
    publisher: Mapped[str | None] = mapped_column(String(255), index=True)
    cover_image_url: Mapped[str | None] = mapped_column(String(2048))
    average_rating: Mapped[float] = mapped_column(default=0.0, nullable=False, index=True)
    rating_count: Mapped[int] = mapped_column(default=0, nullable=False, index=True)

    authors: Mapped[list["Author"]] = relationship(secondary=book_authors, back_populates="books")
    genres: Mapped[list["Genre"]] = relationship(secondary=book_genres, back_populates="books")
    ratings: Mapped[list["Rating"]] = relationship(back_populates="book", cascade="all, delete-orphan")
    favorites: Mapped[list["Favorite"]] = relationship(back_populates="book", cascade="all, delete-orphan")
    reading_history: Mapped[list["ReadingHistory"]] = relationship(back_populates="book", cascade="all, delete-orphan")
    recommendations: Mapped[list["RecommendationHistory"]] = relationship(back_populates="book", cascade="all, delete-orphan")
