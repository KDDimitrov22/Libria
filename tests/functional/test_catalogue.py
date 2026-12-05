"""Functional tests for Phase 2 catalogue browsing."""

from __future__ import annotations

from extensions import db
from models import Author, Book, Genre
from services.book_service import BookService


def seed_catalogue() -> dict[str, Book]:
    """Create a small catalogue with deliberate differences for filtering tests."""
    fantasy = Genre(name="Fantasy", slug="fantasy")
    science_fiction = Genre(name="Science Fiction", slug="science-fiction")
    le_guin = Author(name="Ursula K. Le Guin")
    butler = Author(name="Octavia E. Butler")
    earthsea = Book(
        title="A Wizard of Earthsea",
        authors=[le_guin],
        genres=[fantasy],
        description="A young wizard learns responsibility.",
        publication_year=1968,
        publisher="Parnassus Press",
        isbn="9780547773742",
        average_rating=4.2,
        rating_count=900,
    )
    left_hand = Book(
        title="The Left Hand of Darkness",
        authors=[le_guin],
        genres=[science_fiction],
        average_rating=4.5,
        rating_count=500,
    )
    parable = Book(
        title="Parable of the Sower",
        authors=[butler],
        genres=[science_fiction],
        average_rating=4.7,
        rating_count=200,
    )
    db.session.add_all([earthsea, left_hand, parable])
    db.session.commit()
    return {"earthsea": earthsea, "left_hand": left_hand, "parable": parable}


def test_catalogue_searches_titles_and_authors(client, app):
    with app.app_context():
        seed_catalogue()

    title_response = client.get("/books?q=Earthsea&scope=title")
    author_response = client.get("/books?q=Le+Guin&scope=author")

    assert title_response.status_code == 200
    assert b"A Wizard of Earthsea" in title_response.data
    assert b"The Left Hand of Darkness" not in title_response.data
    assert author_response.status_code == 200
    assert b"A Wizard of Earthsea" in author_response.data
    assert b"The Left Hand of Darkness" in author_response.data
    assert b"Parable of the Sower" not in author_response.data


def test_catalogue_filters_and_sorts_books(client, app):
    with app.app_context():
        seed_catalogue()

    response = client.get("/books?genre=science-fiction&sort=rating")
    body = response.data.decode()

    assert response.status_code == 200
    assert "A Wizard of Earthsea" not in body
    assert body.index("Parable of the Sower") < body.index("The Left Hand of Darkness")


def test_book_detail_and_missing_book_response(client, app):
    with app.app_context():
        books = seed_catalogue()
        book_id = books["earthsea"].id

    response = client.get(f"/books/{book_id}")
    missing = client.get("/books/9999")

    assert response.status_code == 200
    assert b"A young wizard learns responsibility." in response.data
    assert b"9780547773742" in response.data
    assert missing.status_code == 404


def test_catalogue_service_paginates_and_sanitizes_filter_values(app):
    with app.app_context():
        seed_catalogue()
        page = BookService().browse(sort="untrusted", page=-8, per_page=1)

        assert page.page == 1
        assert page.total == 3
        assert page.total_pages == 3
        assert len(page.books) == 1


def test_reading_links_identify_the_novel(client):
    author = Author(name="Harper Lee")
    novel = Book(title="To Kill a Mockingbird", authors=[author])
    companion = Book(title="To Kill a Mockingbird Study Guide")
    db.session.add_all([novel, companion])
    db.session.commit()
    body = client.get(f"/books/{novel.id}").data
    assert b'href="https://www.overdrive.com/media/1740251/' in body
    assert b'href="https://books.apple.com/us/book/' in body
    assert b"Where to read" not in client.get(f"/books/{companion.id}").data
