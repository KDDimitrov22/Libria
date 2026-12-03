"""Exercise mobile requests with CSRF enabled and isolated reader accounts."""
from datetime import UTC, datetime, timedelta
from io import BytesIO
import re

import pytest

from ai.computer_vision import readers
from extensions import db
from models import ApiToken, Book, User
from .test_catalogue import seed_catalogue
from .test_recognition import cover

API = "/api/v1"


def account(name="first"):
    return {"username": name, "email": f"{name}@example.org", "password": "long-enough-password"}


def register_and_login(client, name="first"):
    data = account(name)
    assert client.post(API + "/auth/register", json=data).status_code == 201
    del data["username"]
    result = client.post(API + "/auth/login", json=data)
    assert result.status_code == 200 and result.json["expires_in"] > 0
    return {"Authorization": "Bearer " + result.json["access_token"]}


@pytest.fixture(autouse=True)
def enable_csrf(app):
    app.config["WTF_CSRF_ENABLED"] = True


def test_token_lifecycle(client):
    headers = register_and_login(client)
    assert client.get(API + "/auth/me", headers=headers).json["user"]["username"] == "first"
    assert client.get(API + "/auth/me").status_code == 401
    assert client.get("/auth/dashboard").status_code == 302
    assert client.post(API + "/auth/register", json=account()).status_code == 409
    credentials = {"email": account()["email"], "password": "incorrect"}
    assert client.post(API + "/auth/login", json=credentials).status_code == 401
    credentials["password"] = account()["password"]
    second = client.post(API + "/auth/login", json=credentials).json["access_token"]
    assert db.session.query(ApiToken).count() == 2
    assert all(t.digest != second for t in db.session.query(ApiToken))
    assert client.post(API + "/auth/logout", headers=headers).status_code == 204
    assert client.get(API + "/auth/me", headers=headers).status_code == 401
    headers = {"Authorization": "Bearer " + second}
    assert client.get(API + "/auth/me", headers=headers).status_code == 200
    user = db.session.query(User).one()
    user.is_active = False
    db.session.commit()
    assert client.get(API + "/auth/me", headers=headers).status_code == 401
    user.is_active = True
    db.session.query(ApiToken).one().expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.session.commit()
    assert client.get(API + "/auth/me", headers=headers).status_code == 401
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
    assert client.get(API + "/auth/me").status_code == 401


def test_catalogue_and_contract(client, app):
    books = seed_catalogue()
    page = client.get(API + "/books?scope=author&q=Le%20Guin&per_page=1&page=2&sort=title").json
    assert page["total"] == 2 and page["total_pages"] == 2 and len(page["books"]) == 1
    book = client.get(API + "/books?genre=fantasy").json["books"][0]
    assert book["id"] == books["earthsea"].id
    assert client.get(API + f"/books/{book['id']}").json == {"book": book}
    spec = client.get(API + "/openapi.json").json
    for rule in app.url_map.iter_rules():
        if rule.endpoint.startswith("api."):
            path = re.sub(r"<int:(\w+)>", r"{\1}", rule.rule.removeprefix(API))
            for method in rule.methods - {"OPTIONS", "HEAD"}:
                assert method.lower() in spec["paths"][path]


def test_library_preferences_and_recommendations(client):
    books = seed_catalogue()
    target = books["earthsea"]
    headers = register_and_login(client)
    other = register_and_login(client, "other")
    shelf = API + f"/library/books/{target.id}"
    fav = API + f"/library/favorites/{target.id}"
    rating = API + f"/library/ratings/{target.id}"
    for status in ("want_to_read", "reading", "read"):
        assert client.put(shelf, headers=headers, json={"status": status}).status_code == 204
    for _ in range(2):
        assert client.put(fav, headers=headers).status_code == 204
        assert client.put(rating, headers=headers, json={"score": 5}).status_code == 204
    history = client.get(API + "/library/history", headers=headers).json["history"]
    assert history[0]["started_at"] and history[0]["completed_at"]
    assert client.get(API + "/library/history", headers=other).json["history"] == []
    shelves = client.get(API + "/library", headers=headers).json
    assert [b["id"] for b in shelves["favorites"]] == [target.id]
    assert shelves["ratings"] == [{"book_id": target.id, "score": 5}]
    choices = client.get(API + "/preferences/choices", headers=headers).json
    prefs = dict(genre_ids=[target.genres[0].id], author_ids=[target.authors[0].id], mode="content")
    assert prefs["mode"] in choices["modes"]
    assert client.put(API + "/preferences", headers=headers, json=prefs).json == prefs
    assert client.get(API + "/preferences", headers=headers).json == prefs
    for limit in (5, 10):
        picks = client.get(API + f"/recommendations?limit={limit}", headers=headers).json["recommendations"]
        assert len(picks) == 2 and all(p["explanation"] and p["book"]["id"] != target.id for p in picks)
    assert client.put(API + "/preferences", headers=headers, json={**prefs, "author_ids": [9999]}).status_code == 400
    assert client.get(API + "/preferences", headers=headers).json == prefs
    assert client.delete(fav, headers=headers).status_code == 204
    assert client.delete(shelf, headers=headers).status_code == 204
    assert client.get(API + "/library", headers=headers).json["read"] == []


@pytest.mark.parametrize("method,path,data,code", [
    ("get", "/missing", None, 404), ("patch", "/books", None, 405),
    ("get", "/books?per_page=0", None, 400), ("get", "/books?page=1&page=2", None, 400),
    ("get", "/books/9999", None, 404), ("post", "/auth/login", None, 415),
    ("post", "/auth/register", [], 400), ("get", "/recommendations?limit=1", None, 400),
    ("put", "/library/books/1", {"status": []}, 400), ("put", "/library/ratings/1", {"score": True}, 400),
    ("put", "/library/favorites/9999", None, 404), ("post", "/recognitions", {}, 415),
])
def test_json_errors(client, method, path, data, code):
    headers = register_and_login(client)
    response = client.open(API + path, method=method.upper(), headers=headers, json=data)
    assert response.status_code == code and response.json["error"]["code"] == code
    assert response.json["error"]["message"]


def test_upload_and_private_confirmation(client, monkeypatch):
    books = seed_catalogue()
    headers = register_and_login(client)
    other = register_and_login(client, "other")
    url = API + "/recognitions"
    for payload, code in [(b"invalid", 400), (b"x" * (8 * 1024**2 + 1), 413)]:
        response = client.post(url, headers=headers, data={"cover": (BytesIO(payload), "upload.jpg")})
        assert response.status_code == code and response.is_json
    monkeypatch.setattr(readers, "read_lines", lambda image: [books["earthsea"].title])
    response = client.post(url, headers=headers, data={"cover": (BytesIO(cover()), "front.png")})
    assert response.status_code == 201
    resource = response.headers["Location"]
    scan = response.json["scan"]
    assert not scan["confirmed"] and scan["candidates"][0]["id"] == books["earthsea"].id
    assert client.get(resource, headers=headers).json["scan"] == scan
    assert client.get(resource, headers=other).status_code == 404
    confirm = resource + "/confirmation"
    book = {"book_id": books["earthsea"].id}
    assert client.put(confirm, json=book, headers=other).status_code == 404
    assert client.put(confirm, json={"book_id": 9999}, headers=headers).status_code == 400
    assert client.put(confirm, json=book, headers=headers).json["scan"]["confirmed"]
    assert client.get(API + "/library", headers=headers).json["favorites"] == []


def test_recommendation_limits_and_cold_start(client):
    db.session.add_all(Book(title=f"Catalogue edition {i}") for i in range(12))
    db.session.commit()
    headers = register_and_login(client)
    for limit in (5, 10):
        response = client.get(API + f"/recommendations?limit={limit}", headers=headers)
        assert response.status_code == 200
        picks = response.json["recommendations"]
        assert len(picks) == len({pick["book"]["id"] for pick in picks}) == limit
