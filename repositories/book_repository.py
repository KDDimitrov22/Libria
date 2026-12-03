"""Persistence queries for the searchable book catalogue."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from models.author import Author
from models.book import Book
from models.genre import Genre


class BookRepository:
    """Encapsulate read-only catalogue queries."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_books(
        self,
        *,
        query: str | None,
        scope: str,
        genre_slug: str | None,
        sort: str,
        page: int,
        per_page: int,
    ) -> tuple[list[Book], int]:
        """Return one catalogue page and the matching book count."""
        identifiers = select(Book.id).distinct()
        if query:
            pattern = f"%{query}%"
            if scope == "title":
                identifiers = identifiers.where(Book.title.ilike(pattern))
            elif scope == "author":
                identifiers = identifiers.join(Book.authors).where(Author.name.ilike(pattern))
            else:
                identifiers = identifiers.outerjoin(Book.authors).where(
                    or_(Book.title.ilike(pattern), Author.name.ilike(pattern))
                )
        if genre_slug:
            identifiers = identifiers.join(Book.genres).where(Genre.slug == genre_slug)

        identifier_subquery = identifiers.subquery()
        total = self._session.scalar(select(func.count()).select_from(identifier_subquery)) or 0
        statement = (
            select(Book)
            .where(Book.id.in_(select(identifier_subquery.c.id)))
            .options(selectinload(Book.authors), selectinload(Book.genres))
            .order_by(*self._order_by(sort), Book.id)
            .offset((page - 1) * per_page)
            .limit(per_page)
        )
        return list(self._session.scalars(statement)), total

    def get_by_id(self, book_id: int) -> Book | None:
        """Fetch one catalogue book with display-ready relationships."""
        statement = (
            select(Book)
            .where(Book.id == book_id)
            .options(selectinload(Book.authors), selectinload(Book.genres))
        )
        return self._session.scalar(statement)

    def list_genres(self) -> list[Genre]:
        """Return genres in a predictable order for the filter UI."""
        return list(self._session.scalars(select(Genre).order_by(Genre.name.asc())))

    @staticmethod
    def _order_by(sort: str):
        if sort == "rating":
            return (Book.average_rating.desc(), Book.rating_count.desc(), Book.title.asc())
        if sort == "title":
            return (Book.title.asc(),)
        return (Book.rating_count.desc(), Book.average_rating.desc(), Book.title.asc())

