"""Public HTTP routes for browsing the book catalogue."""

from __future__ import annotations

from flask import Blueprint, abort, render_template, request
from flask_login import current_user
from services.reader_service import ReaderService

from services.book_service import BookNotFoundError, BookService, reading_links


book_bp = Blueprint("books", __name__, url_prefix="/books")


@book_bp.get("")
def catalogue():
    """Render searchable, filterable and sortable catalogue results."""
    service = BookService()
    page = service.browse(
        query=request.args.get("q"),
        scope=request.args.get("scope", "all"),
        genre_slug=request.args.get("genre"),
        sort=request.args.get("sort", "popularity"),
        page=request.args.get("page", default=1, type=int) or 1,
    )
    return render_template(
        "books/catalogue.html",
        catalogue=page,
        genres=service.available_genres(),
        filters={
            "query": request.args.get("q", ""),
            "scope": request.args.get("scope", "all"),
            "genre": request.args.get("genre", ""),
            "sort": request.args.get("sort", "popularity"),
        },
    )


@book_bp.get("/<int:book_id>")
def detail(book_id: int):
    """Render a single book's full catalogue metadata."""
    try:
        book = BookService().get_book(book_id)
    except BookNotFoundError:
        abort(404)
    state = None
    if current_user.is_authenticated:
        reader = ReaderService()
        reader.record_view(current_user.id, book.id)
        state = reader.book_state(current_user.id, book.id)
    return render_template("books/detail.html", book=book, state=state, reading_links=reading_links(book))

