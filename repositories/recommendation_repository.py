"""Read models into a recommendation-friendly, framework-independent snapshot."""

from __future__ import annotations

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from models.book import Book, book_authors
from models.favorite import Favorite
from models.progression import ReadingEvent
from models.rating import Rating
from models.reading_history import ReadingHistory, ReadingStatus
from models.user_genre_preference import UserGenrePreference


class RecommendationRepository:
    """Keep recommendation data extraction out of services and Flask routes."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def catalogue_frame(self) -> pd.DataFrame:
        """Return catalogue metadata required by content and popularity models."""
        books = self._session.scalars(
            select(Book).options(selectinload(Book.authors), selectinload(Book.genres))
        ).all()
        return pd.DataFrame(
            [
                {
                    "book_id": book.id,
                    "title": book.title,
                    "author": " | ".join(author.name for author in book.authors),
                    "genres": " | ".join(genre.name for genre in book.genres),
                    "description": book.description or "",
                    "publisher": book.publisher or "",
                    "average_rating": book.average_rating,
                    "rating_count": book.rating_count,
                }
                for book in books
            ],
            columns=[
                "book_id", "title", "author", "genres", "description", "publisher",
                "average_rating", "rating_count",
            ],
        )

    def ratings_frame(self) -> pd.DataFrame:
        """Return explicit rating events; these are the collaborative observations."""
        rows = self._session.execute(select(Rating.user_id, Rating.book_id, Rating.score)).all()
        return pd.DataFrame(rows, columns=["user_id", "book_id", "rating"])

    def by_authors(self, author_ids):
        return set(self._session.scalars(select(book_authors.c.book_id).where(
            book_authors.c.author_id.in_(author_ids))))

    def books_by_id(self, ids):
        books = self._session.scalars(select(Book).where(Book.id.in_(ids))
                                      .options(selectinload(Book.authors)))
        return {book.id: book for book in books}

    def positive_book_ids(self, user_id: int) -> set[int]:
        """Return strong explicit signals: favourites and ratings of four or five."""
        favorites = set(self._session.scalars(select(Favorite.book_id).where(Favorite.user_id == user_id)))
        liked_ratings = set(
            self._session.scalars(
                select(Rating.book_id).where(Rating.user_id == user_id, Rating.score >= 4)
            )
        )
        return favorites | liked_ratings

    def excluded_book_ids(self, user_id: int) -> set[int]:
        """Avoid re-serving rated books or books already marked read."""
        rated = set(self._session.scalars(select(Rating.book_id).where(Rating.user_id == user_id)))
        read = set(
            self._session.scalars(
                select(ReadingHistory.book_id).where(
                    ReadingHistory.user_id == user_id,
                    ReadingHistory.status == ReadingStatus.READ,
                )
            )
        )
        completed = self._session.scalars(select(ReadingEvent.book_id).filter_by(
            user_id=user_id, activity="completion").where(ReadingEvent.book_id.is_not(None)))
        return rated | read | set(completed)

    def preferred_genres(self, user_id: int) -> list[str]:
        """Return user-selected genres ordered by preference weight."""
        statement = (
            select(UserGenrePreference)
            .where(UserGenrePreference.user_id == user_id)
            .options(selectinload(UserGenrePreference.genre))
            .order_by(UserGenrePreference.weight.desc())
        )
        return [preference.genre.name for preference in self._session.scalars(statement)]
