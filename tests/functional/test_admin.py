"""Role enforcement and catalogue administration workflows."""
import pytest

from extensions import db
from models import Author, Book, Genre, Role, User


def sign_in(client, role):
    reader = User(username="editor", email="editor@example.org", role=role)
    reader.set_password("a-long-editor-password")
    db.session.add(reader)
    db.session.commit()
    client.post("/auth/login", data={"email": reader.email, "password": "a-long-editor-password"})


def test_admin_routes_reject_non_admins(app, client):
    assert client.get("/admin/").status_code == 302
    sign_in(client, Role.USER)
    assert client.get("/admin/").status_code == 403
    assert client.post("/admin/books/new", data={"title": "Forbidden"}).status_code == 403
    assert db.session.query(Book).count() == 0


def test_manage_catalogue(app, client):
    sign_in(client, Role.ADMIN)
    assert client.get("/admin/").status_code == 200
    assert client.post("/admin/authors/new", data={"name": "Virginia Woolf"}).status_code == 302
    assert client.post("/admin/genres/new", data={"name": "Fiction", "slug": "fiction", "parent_id": 0}).status_code == 302
    author, genre = db.session.query(Author).one(), db.session.query(Genre).one()
    data = {"title": "The Waves", "authors": [author.id], "genres": [genre.id], "publication_year": "1931"}
    assert client.post("/admin/books/new", data=data).status_code == 302
    book = db.session.query(Book).one()
    assert book.authors == [author] and book.genres == [genre]
    assert b"The Waves" in client.get("/admin/books?q=waves").data
    assert b"Delete book?" in client.get(f"/admin/books/{book.id}/delete").data
    assert client.post(f"/admin/books/{book.id}/edit", data={**data, "title": "Revised edition"}).status_code == 302
    assert book.title == "Revised edition"
    assert client.post(f"/admin/books/{book.id}/delete").status_code == 302
    assert db.session.query(Book).count() == 0
    for kind, entity in (("authors", author), ("genres", genre)):
        assert client.post(f"/admin/{kind}/{entity.id}/delete").status_code == 302


@pytest.mark.parametrize("data", [
    {"title": "Unknown author", "authors": [999]},
    {"title": "Bad ISBN", "isbn": "123"},
    {"title": "Invalid cover URL", "cover_image_url": "javascript:alert(1)"},
    {"title": "   "},
])
def test_admin_rejects_bad_book_input(app, client, data):
    sign_in(client, Role.ADMIN)
    assert client.post("/admin/books/new", data=data).status_code == 400
    assert db.session.query(Book).count() == 0
