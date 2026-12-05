"""Migration/backfill and simultaneous awards on a disposable PostgreSQL schema."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from flask_migrate import upgrade
from sqlalchemy import create_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from app import create_app
from extensions import db
from models import Book, ReadingHistory, ReadingStatus, User
from models.progression import EarnedBadge
from services import progression_service
from services.reader_service import ReaderService


def test_postgres_migration_and_concurrent_rewards():
    uri = os.getenv("LIBRIA_TEST_POSTGRES")
    if not uri:
        pytest.skip(
            "Set LIBRIA_TEST_POSTGRES to a disposable database with schema creation rights."
        )
    schema = "journal_test_" + uuid4().hex
    engine = create_engine(uri)
    with engine.begin() as conn:
        conn.execute(CreateSchema(schema))
    app = create_app(
        "testing",
        SQLALCHEMY_DATABASE_URI=uri,
        SQLALCHEMY_ENGINE_OPTIONS={"connect_args": {"options": "-csearch_path=" + schema}},
    )
    try:
        with app.app_context():
            upgrade(revision="851df492cc71")
            user = User(username="reader", email="reader@example.org", password_hash="unused")
            old, book = Book(title="Historical book"), Book(title="Current book")
            db.session.add_all([user, old, book])
            db.session.flush()
            uid, bid = user.id, book.id
            db.session.add(ReadingHistory(user_id=uid, book_id=old.id, status=ReadingStatus.READ))
            db.session.commit()
            upgrade()
            assert progression_service.reader_level(uid)["xp"] == 100
            assert db.session.get(EarnedBadge, (uid, "first_chapter"))
            ReaderService().status(uid, old.id, "paused")
            ReaderService().status(uid, old.id, "read")
            assert progression_service.reader_level(uid)["xp"] == 100
        barrier = Barrier(3)

        def writer():
            with app.app_context():
                barrier.wait(timeout=15)
                progression_service.log_pages(uid, bid, 200, 50, "page")
                ReaderService().status(uid, bid, "read")

        with ThreadPoolExecutor(3) as pool:
            jobs = [pool.submit(writer) for _ in range(3)]
            for job in jobs:
                job.result(timeout=30)
        with app.app_context():
            summary = progression_service.stats(uid)
            assert (summary["xp"], summary["pages"], summary["books"], summary["sessions"]) == (
                210,
                50,
                2,
                1,
            )
    finally:
        with app.app_context():
            db.session.remove()
            db.engine.dispose()
        with engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        engine.dispose()
