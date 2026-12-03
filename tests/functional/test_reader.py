"""Verify the catalogue-to-library workflow using the real recommendation service."""
from extensions import db
from models import Favorite, Rating, ReadingHistory
from models.reader import RecentView
from .test_authentication import register
from .test_catalogue import seed_catalogue


def test_reader_journey(client):
    books = seed_catalogue()
    book = books["earthsea"]
    register(client)
    assert client.get(f"/books/{book.id}").status_code == 200
    assert db.session.query(RecentView).count() == 1
    path = f"/library/{book.id}"
    for action, data in [
        ("favorite", {"saved": "1"}), ("favorite", {"saved": "1"}),
        ("status", {"status": "reading"}), ("status", {"status": "read"}),
        ("rate", {"score": "4"}), ("rate", {"score": "5"}),
    ]:
        assert client.post(f"{path}/{action}", data=data).status_code == 303
    assert db.session.query(Favorite).count() == 1
    assert db.session.query(Rating).one().score == 5
    assert db.session.query(ReadingHistory).one().completed_at
    assert book.rating_count == 901
    assert b"5/5" in client.get("/library").data
    assert b"1 completed" in client.get("/auth/dashboard").data
    prefs = {"author_ids": book.authors[0].id, "genre_ids": book.genres[0].id, "mode": "content"}
    assert client.post("/library/preferences", data=prefs).status_code == 303
    assert b'value="content" selected' in client.get("/auth/profile").data
    for limit in (5, 10):
        response = client.get(f"/recommendations?limit={limit}")
        assert response.status_code == 200
        assert f'href="/books/{book.id}"'.encode() not in response.data
        assert b"The Left Hand of Darkness" in response.data
        assert b"one of your favourite authors" in response.data
    assert client.get("/recommendations?limit=999").status_code == 400
    client.post("/auth/logout")
    register(client, username="second", email="second@example.org")
    assert b"A Wizard of Earthsea" not in client.get("/library").data
    assert b"0 completed" in client.get("/auth/dashboard").data


def test_reader_writes_require_session_and_valid_input(client, app):
    book = seed_catalogue()["earthsea"]
    path = f"/library/{book.id}/rate"
    assert client.post(path, data={"score": "5"}).status_code == 302
    register(client)
    assert b"between 1 and 5" in client.post(path, data={"score": "6"}, follow_redirects=True).data
    assert db.session.query(Rating).count() == 0
    app.config["WTF_CSRF_ENABLED"] = True
    assert client.post(path, data={"score": "5"}).status_code == 400
    assert db.session.query(Rating).count() == 0
