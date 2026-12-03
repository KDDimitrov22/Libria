"""Coordinate edits to catalogue entries and their relationships."""
from sqlalchemy.exc import IntegrityError

from repositories import admin_repository as repo


def save(kind, record, data):
    if kind == "books":
        for field in ("title", "isbn", "description", "publisher", "publication_year", "cover_image_url"):
            setattr(record, field, data[field] or None)
        authors = repo.selected("authors", data["authors"])
        genres = repo.selected("genres", data["genres"])
        record.authors = authors
        record.genres = genres
    elif kind == "authors":
        record.name = data["name"]
        record.biography = data["biography"] or None
    else:
        parent_id = data["parent_id"] or None
        ancestor = repo.get_record("genres", parent_id) if parent_id else None
        visited = set()
        while ancestor:
            if ancestor.id == record.id or ancestor.id in visited:
                raise ValueError("Choose a parent outside this genre's descendants.")
            visited.add(ancestor.id)
            ancestor = ancestor.parent
        record.name = data["name"]
        record.slug = data["slug"]
        record.parent_id = parent_id
    try:
        repo.persist(record)
    except IntegrityError as exc:
        raise ValueError("This entry conflicts with catalogue metadata. Check the name, slug or ISBN.") from exc


def delete(record):
    try:
        repo.persist(record, delete=True)
    except IntegrityError as exc:
        raise ValueError("This entry is in use and cannot be deleted.") from exc
