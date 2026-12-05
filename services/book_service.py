"""Book catalogue business workflows."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil

from extensions import db
from models.book import Book
from models.genre import Genre
from repositories.book_repository import BookRepository


class BookNotFoundError(LookupError):
    """Raised when a requested catalogue book does not exist."""


def reading_links(book: Book) -> tuple[tuple[str, str], ...]:
    """Return verified work-level links for the original Harper Lee novel."""
    title = " ".join(book.title.casefold().split())
    authors = {author.name.casefold().strip() for author in book.authors}
    if title == "to kill a mockingbird" and authors.intersection({"harper lee", "lee, harper"}):
        return (
            ("Check library ebook availability on OverDrive",
             "https://www.overdrive.com/media/1740251/to-kill-a-mockingbird"),
            ("Buy the enhanced ebook on Apple Books (US)",
             "https://books.apple.com/us/book/to-kill-a-mockingbird-enhanced-edition/id874425223"),
        )
    return ()


@dataclass(frozen=True)
class CataloguePage:
    """A page of books plus the state needed to render pagination."""

    books: list[Book]
    total: int
    page: int
    per_page: int

    @property
    def total_pages(self) -> int:
        """Return at least one page so an empty catalogue renders naturally."""
        return max(1, ceil(self.total / self.per_page))

    @property
    def has_previous(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages


class BookService:
    """Validate catalogue inputs and delegate persistence work to the repository."""

    PER_PAGE = 12
    SEARCH_SCOPES = {"all", "title", "author"}
    SORT_OPTIONS = {"popularity", "rating", "title"}

    def __init__(self, repository: BookRepository | None = None) -> None:
        self._repository = repository or BookRepository(db.session)

    def browse(
        self,
        *,
        query: str | None = None,
        scope: str = "all",
        genre_slug: str | None = None,
        sort: str = "popularity",
        page: int = 1,
        per_page: int | None = None,
    ) -> CataloguePage:
        """Find books using user-controlled catalogue filters safely."""
        cleaned_query = (query or "").strip()[:150] or None
        cleaned_scope = scope if scope in self.SEARCH_SCOPES else "all"
        cleaned_sort = sort if sort in self.SORT_OPTIONS else "popularity"
        cleaned_genre = (genre_slug or "").strip()[:120] or None
        page_size = min(max(per_page or self.PER_PAGE, 1), 100)
        requested_page = max(page, 1)

        books, total = self._repository.list_books(
            query=cleaned_query,
            scope=cleaned_scope,
            genre_slug=cleaned_genre,
            sort=cleaned_sort,
            page=requested_page,
            per_page=page_size,
        )
        return CataloguePage(books=books, total=total, page=requested_page, per_page=page_size)

    def get_book(self, book_id: int) -> Book:
        """Return one book or a domain-specific not-found error."""
        book = self._repository.get_by_id(book_id)
        if book is None:
            raise BookNotFoundError(f"No book exists with id {book_id}.")
        return book

    def available_genres(self) -> list[Genre]:
        """Return the genre choices for the public filter."""
        return self._repository.list_genres()

