from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from extensions import db
from models import Book, User
from models.progression import EarnedBadge, ReaderReport, ReadingEvent
from services import progression_service as progress

from .test_mobile_api import register_and_login

API = "/api/v1"


def test_journal_rewards_and_shelf_retries(client):
    auth = register_and_login(client)
    book = Book(title="Snow Country")
    db.session.add(book)
    db.session.commit()
    bid = book.id
    action = lambda **data: client.post(API + "/journal/actions", headers=auth, json=data)
    get = lambda view: client.get(API + "/journal", query_string={"view": view}, headers=auth)
    assert client.get(API + "/journal").status_code == 401
    assert (
        action(action="goal", kind="goal", metric="pages", period="week", target=50).status_code
        == 200
    )
    assert (
        action(
            action="goal", kind="challenge", metric="books", period="month", target=1
        ).status_code
        == 200
    )
    pages = dict(action="pages", book=bid, total=400, unit="percent", position=25)
    for position in (25, 10, 25):
        assert action(**{**pages, "position": position}).json["level"]["xp"] == 70
    assert action(**{**pages, "total": 500}).status_code == 400
    assert action(**{**pages, "position": 101}).status_code == 400
    assert action(**pages, xp=500).status_code == 400
    assert (
        action(
            action="review", book=bid, text="The snowfall changes the entire setting."
        ).status_code
        == 400
    )
    picks = client.get(API + "/recommendations?limit=5", headers=auth).json["recommendations"]
    assert picks[0]["book"]["id"] == bid
    path = API + f"/library/books/{bid}"
    for state in ("paused", "abandoned", "reading", "read"):
        assert client.put(path, headers=auth, json={"status": state}).status_code == 204
    assert get("overview").json["level"]["xp"] == 320
    assert client.delete(path, headers=auth).status_code == 204
    assert client.put(path, headers=auth, json={"status": "read"}).status_code == 204
    for _ in range(2):
        assert (
            action(action="review", book=bid, text="The snowfall changes the entire setting.").json[
                "level"
            ]["xp"]
            == 340
        )
    assert get("goals").status_code == 200
    assert get("badges").status_code == 200
    badge = db.session.scalar(select(EarnedBadge).filter_by(code="first_chapter"))
    assert badge.unlocked and progress.stats(badge.user_id)["recommended"] == 1
    assert client.get(API + "/recommendations", headers=auth).json["recommendations"] == []


def test_social_privacy_challenge_and_block(client):
    a = register_and_login(client, "alice")
    b = register_and_login(client, "bruno")
    c = register_and_login(client, "clara")
    alice, bruno, clara = db.session.scalars(select(User).order_by(User.id)).all()

    def cmd(auth, action, **values):
        return client.post(
            API + "/journal/actions", headers=auth, json=dict(action=action, **values)
        )

    def view(auth, section, **values):
        return client.get(API + "/journal", headers=auth, query_string=dict(view=section, **values))

    assert view(a, "friend", reader=bruno.id).status_code == 404
    assert b"bruno" not in view(a, "friends", name="br").data
    assert b"bruno" in view(a, "friends", name="bruno").data
    for action, auth, other in [
        ("request", a, bruno),
        ("cancel", a, bruno),
        ("request", a, bruno),
        ("decline", b, alice),
        ("request", b, alice),
        ("accept", a, bruno),
    ]:
        assert cmd(auth, action, reader=other.id).status_code == 200
    assert b"Reading comparison" not in view(a, "friend", reader=bruno.id).data
    flags = dict(public_profile="no", comparisons="yes", global_rank="yes", share_activity="yes")
    for auth in (a, b):
        assert cmd(auth, "privacy", **flags).status_code == 200
    profile = view(a, "friend", reader=bruno.id)
    assert b"Reading comparison" in profile.data and b"example.org" not in profile.data
    book = Book(title="Shared edition")
    db.session.add(book)
    db.session.commit()
    assert cmd(b, "share", book=book.id, enabled="yes").status_code == 200
    assert b"Shared edition" in view(a, "friend", reader=bruno.id).data
    assert (
        cmd(b, "goal", kind="challenge", period="month", metric="books", target=3).status_code
        == 200
    )
    goal = progress.active_goals(bruno.id)[0]
    assert cmd(c, "join", goal=goal.id).status_code == 404
    assert cmd(a, "join", goal=goal.id).status_code == 200
    assert b"Reading alongside bruno" in view(a, "goals").data
    assert b"bruno" in view(a, "rankings", scope="global").data
    assert (
        cmd(a, "report", reader=bruno.id, reason="Please review this account.").status_code == 200
    )
    assert db.session.get(ReaderReport, (alice.id, bruno.id))
    assert cmd(b, "block", reader=alice.id).status_code == 200
    assert view(a, "friend", reader=bruno.id).status_code == 404
    assert cmd(a, "request", reader=bruno.id).status_code == 404
    assert b"bruno" not in view(a, "rankings", scope="global").data
    assert "bruno" not in [p["title"] for p in view(a, "friends", name="bruno").json["panels"]]
    assert cmd(b, "unblock", reader=alice.id).status_code == 200
    assert view(a, "friend", reader=bruno.id).status_code == 404


def test_streak_and_month_boundary(app, monkeypatch):
    user = User(username="reader", email="reader@example.org", password_hash="unused")
    book = Book(title="A long novel")
    db.session.add_all([user, book])
    db.session.commit()
    day = datetime(2026, 1, 1, 12, tzinfo=UTC)
    monkeypatch.setattr(progress, "now", lambda: day)
    for i in range(30):
        progress.log_pages(user.id, book.id, 2000, (i + 1) * 40, "page")
        day += timedelta(days=1)
    summary = progress.stats(user.id)
    assert summary["xp"] == 290 and summary["best_streak"] == 30
    assert summary["sessions"] == 30 and summary["best_month"] == 1200
    assert {"consistent_reader", "dedicated_reader", "reading_marathon"} <= set(
        db.session.scalars(select(EarnedBadge.code))
    )
    day += timedelta(days=2)
    assert progress.stats(user.id)["streak"] == 0 and progress.stats(user.id)["xp"] == 290
    with pytest.raises(ValueError):
        progress.log_pages(user.id, book.id, 2000, 1600, "page")
    assert progress.level_info(100)["remaining"] == round(100 * 2**1.25)


def test_web_journal_and_controls(client):
    from .test_authentication import register

    register(client)
    book = Book(title="Journal test edition")
    db.session.add(book)
    db.session.commit()
    edition = client.get("/journal", query_string={"view": "book", "book": book.id})
    assert edition.status_code == 200 and b"Pages in this edition" in edition.data
    for view in ("overview", "goals", "friends", "badges", "privacy", "rankings"):
        assert client.get("/journal", query_string={"view": view}).status_code == 200
    assert b"Open reading journal" in client.get("/auth/dashboard").data
    assert (
        client.post(
            "/journal?view=goals",
            data={
                "action": "goal",
                "kind": "goal",
                "period": "year",
                "metric": "books",
                "target": "2",
            },
        ).status_code
        == 303
    )
    assert b"0 / 2" in client.get("/journal?view=goals").data
    assert client.get("/admin/reports").status_code == 403


def test_rank_pages_keep_own_position_and_apply_period_boundaries(app):
    from models.progression import SocialSettings
    from services.social_service import leaderboard

    readers = [
        User(username=f"reader{i}", email=f"r{i}@example.org", password_hash="unused")
        for i in range(23)
    ]
    db.session.add_all(readers)
    db.session.flush()
    today = progress.now().date()
    start, _ = progress.period_bounds("week", today)
    for user in readers:
        db.session.add(SocialSettings(user_id=user.id, global_rank=True, comparisons=True))
    for day, xp, activity, pages in [
        (start - timedelta(days=1), 100, "completion", 0),
        (today, 20, "pages", 100),
    ]:
        db.session.add(
            ReadingEvent(
                user_id=readers[0].id, key=activity, day=day, xp=xp, activity=activity, pages=pages
            )
        )
    db.session.commit()
    uid = readers[-1].id
    rows, mine, more = leaderboard(uid, "global", "week", "xp", 1)
    assert more and len(rows) == 20 and mine["rank"] == 23 and rows[0]["score"] == 20
    assert [r["id"] for r in rows] == [u.id for u in readers[:20]]
    rows, _, more = leaderboard(uid, "global", "all", "xp", 2)
    assert not more and len(rows) == 3
    for metric, score in [("xp", 120), ("books", 1), ("pages", 100), ("days", 2)]:
        assert leaderboard(uid, "global", "all", metric, 1)[0][0]["score"] == score


def test_achievement_catalogue_and_configured_awards(app):
    from models import Genre

    user = User(username="reader", email="reader@example.org", password_hash="unused")
    genres = [Genre(name=str(i), slug=str(i)) for i in range(5)]
    books = [Book(title=f"Title {i}", genres=[genres[i % 5]]) for i in range(100)]
    db.session.add_all([user, *books])
    db.session.flush()
    today = progress.now().date()
    for i, book in enumerate(books):
        day = today - timedelta(days=i // 3)
        db.session.add(
            ReadingEvent(
                user_id=user.id,
                book_id=book.id,
                key=f"book:{book.id}",
                day=day,
                xp=100,
                activity="completion",
                recommended=i < 5,
            )
        )
        if i < 10:
            db.session.add(
                ReadingEvent(
                    user_id=user.id,
                    book_id=book.id,
                    key=f"review:{book.id}",
                    day=day,
                    xp=20,
                    activity="review",
                )
            )
    db.session.add(
        ReadingEvent(
            user_id=user.id,
            book_id=books[0].id,
            key="pages:fixture",
            day=today,
            xp=200,
            pages=1000,
            activity="pages",
        )
    )
    progress.evaluate(user.id)
    db.session.commit()
    assert all(b["unlocked"] for b in progress.gallery(user.id))
    assert len(progress.gallery(user.id)) == 10
    new = User(username="other", email="other@example.org", password_hash="unused")
    db.session.add(new)
    db.session.commit()
    app.config["READING_REWARDS"] = {**app.config["READING_REWARDS"], "pages": 3}
    for pos in (50, 150, 300, 500):
        progress.log_pages(new.id, books[0].id, 800, pos, "page")
    assert progress.reader_level(new.id)["xp"] == 30
    with pytest.raises(ValueError):
        progress.log_pages(new.id, books[1].id, 100, 1, "page")
