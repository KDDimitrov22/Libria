from flask import abort, current_app, g, request, send_from_directory
from pathlib import Path

from controllers.api import api
from controllers.api.contracts import edition, query_fields, query_int
from services.book_service import BookNotFoundError, BookService
from services.discovery_service import recommendations_for_display


@api.get("/openapi.json")
def openapi():
    return send_from_directory(Path(current_app.root_path) / "docs", "openapi.json")


@api.get("/books")
def books():
    query_fields("page", "per_page", "q", "genre", "scope", "sort")
    scope = request.args.get("scope", "all")
    sort = request.args.get("sort", "popularity")
    q, genre = request.args.get("q", ""), request.args.get("genre", "")
    if scope not in BookService.SEARCH_SCOPES or sort not in BookService.SORT_OPTIONS:
        abort(400, "Unsupported search scope or sort order.")
    if len(q) > 150 or len(genre) > 120 or "\x00" in q + genre:
        abort(400, "Invalid catalogue filter.")
    page = BookService().browse(query=q, genre_slug=genre, scope=scope, sort=sort,
                                page=query_int("page", 1, 2147483647),
                                per_page=query_int("per_page", BookService.PER_PAGE, 100))
    return dict(books=[edition(b) for b in page.books], page=page.page, per_page=page.per_page,
                total=page.total, total_pages=page.total_pages)


@api.get("/books/<int:book_id>")
def book(book_id):
    try:
        return {"book": edition(BookService().get_book(book_id))}
    except BookNotFoundError:
        abort(404, "Book not found.")


@api.get("/recommendations")
def recommendations():
    query_fields("limit")
    limit = query_int("limit", 10, 10)
    if limit not in (5, 10):
        abort(400, "Choose a limit of 5 or 10.")
    picks, warning = recommendations_for_display(g.reader_id, limit)
    return dict(recommendations=[dict(book=edition(b), explanation=why) for b, why in picks],
                warning=warning)
