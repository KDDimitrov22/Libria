"""Phase 1 persistence-model tests."""

from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Author, Book, Favorite, Genre, Rating, Role, User


def make_user() -> User:
    user = User(username="reader", email="reader@example.com", role=Role.USER)
    user.set_password("correct-horse-battery-staple")
    return user


def test_user_passwords_are_hashed_and_verifiable(app):
    with app.app_context():
        user = make_user()
        db.session.add(user)
        db.session.commit()

        assert user.password_hash != "correct-horse-battery-staple"
        assert user.check_password("correct-horse-battery-staple")
        assert not user.check_password("incorrect")


def test_catalogue_relationships_and_unique_user_interactions(app):
    with app.app_context():
        user = make_user()
        author = Author(name="Ursula K. Le Guin")
        genre = Genre(name="Science Fiction", slug="science-fiction")
        book = Book(title="The Left Hand of Darkness", authors=[author], genres=[genre])
        db.session.add_all([user, book])
        db.session.commit()

        assert book.authors == [author]
        assert book.genres == [genre]

        db.session.add(Rating(user=user, book=book, score=5))
        db.session.commit()
        db.session.add(Rating(user=user, book=book, score=4))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        db.session.add(Favorite(user=user, book=book))
        db.session.commit()
        db.session.add(Favorite(user=user, book=book))
        with pytest.raises(IntegrityError):
            db.session.commit()
