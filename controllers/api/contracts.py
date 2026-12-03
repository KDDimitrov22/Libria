"""Shared validation and serialization for HTTP resources."""
from flask import abort, request


def body(*fields: str) -> dict:
    if not request.is_json:
        abort(415, "Send an application/json body.")
    data = request.get_json()
    if not isinstance(data, dict) or set(data) != set(fields):
        abort(400, "Expected exactly these fields: " + ", ".join(fields))
    return data


def integer(value, low=1, high=2147483647):
    if type(value) is not int or not low <= value <= high:
        abort(400, f"Expected an integer between {low} and {high}.")
    return value


def query_fields(*allowed):
    if set(request.args) - set(allowed) or any(len(values) != 1 for _, values in request.args.lists()):
        abort(400, "Unknown or repeated query parameter.")


def query_int(name, default, high):
    raw = request.args.get(name)
    if raw is None:
        return default
    if len(raw) > 10 or not raw.isascii() or not raw.isdecimal():
        abort(400, f"Invalid {name}.")
    return integer(int(raw), high=high)


def named(item):
    return {"id": item.id, "name": item.name}


def edition(book):
    return dict(id=book.id, title=book.title, authors=[named(a) for a in book.authors],
                genres=[{**named(g), "slug": g.slug} for g in book.genres], isbn=book.isbn,
                publisher=book.publisher, publication_year=book.publication_year,
                description=book.description, cover_image_url=book.cover_image_url,
                average_rating=book.average_rating, rating_count=book.rating_count)


def profile(user):
    return {key: getattr(user, key) for key in ("id", "username", "email", "first_name", "last_name", "bio")}
