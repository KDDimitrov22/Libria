from datetime import UTC

from flask import abort, g, request

from controllers.api import api
from controllers.api.contracts import body, edition, integer, named
from models.reading_history import ReadingStatus
from services.reader_service import ReaderService


@api.get("/library")
def shelves():
    from services.progression_service import reader_level
    groups = ReaderService().library(g.reader_id)
    ratings = groups.pop("ratings")
    return {**{name: [edition(b) for b in books] for name, books in groups.items()},
            "ratings": [dict(book_id=r.book_id, score=r.score) for r in ratings],
            "level":reader_level(g.reader_id)}


def change(method, book_id, value):
    try:
        reached_level = method(g.reader_id, book_id, value)
    except ValueError as exc:
        abort(400, str(exc))
    except LookupError:
        abort(404, "Book not found.")
    return "", 204, {"X-Libria-Level-Up":str(reached_level)} if reached_level else {}


@api.route("/library/books/<int:book_id>", methods=["PUT", "DELETE"])
def reading_status(book_id):
    status = ""
    if request.method == "PUT":
        status = body("status")["status"]
        if not isinstance(status, str) or status not in {s.value for s in ReadingStatus}:
            abort(400, "Choose a supported reading status.")
    return change(ReaderService().status, book_id, status)


@api.route("/library/favorites/<int:book_id>", methods=["PUT", "DELETE"])
def favorite(book_id):
    return change(ReaderService().favorite, book_id, "1" if request.method == "PUT" else "0")


@api.put("/library/ratings/<int:book_id>")
def rate(book_id):
    score = integer(body("score")["score"], high=5)
    return change(ReaderService().rate, book_id, str(score))


def timestamp(value):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


@api.get("/library/history")
def history():
    return {"history": [dict(book_id=r.book_id, status=r.status.value,
                             started_at=timestamp(r.started_at), completed_at=timestamp(r.completed_at))
                        for r in ReaderService().history(g.reader_id)]}


@api.route("/preferences", methods=["GET", "PUT"])
def preferences():
    service = ReaderService()
    if request.method == "PUT":
        data = body("genre_ids", "author_ids", "mode")
        for field in ("genre_ids", "author_ids"):
            ids = data[field]
            if not isinstance(ids, list) or len(ids) > 500:
                abort(400, "Expected a list of at most 500 catalogue IDs.")
            for identifier in ids:
                integer(identifier)
        if not isinstance(data["mode"], str):
            abort(400, "Expected a recommendation mode.")
        try:
            service.save_preferences(g.reader_id, data["genre_ids"], data["author_ids"], data["mode"])
        except ValueError as exc:
            abort(400, str(exc))
    prefs = service.preferences(g.reader_id)
    return dict(genre_ids=sorted(prefs["genre_ids"]), author_ids=sorted(prefs["author_ids"]), mode=prefs["mode"])


@api.get("/preferences/choices")
def choices():
    genres, authors = ReaderService().preference_choices()
    return dict(genres=[named(x) for x in genres], authors=[named(x) for x in authors],
                modes=list(ReaderService.MODES))
