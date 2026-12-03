"""Persistence for reader-owned catalogue interactions."""
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from extensions import db
from models import Author, Book, Favorite, Genre, Rating, ReadingHistory, User, UserGenrePreference
from models.reader import PreferredAuthor, ReaderSettings, RecentView


class ReaderRepository:
    def __init__(self):
        self.session = db.session

    def lock_reader(self, user_id):
        self.session.execute(select(User.id).where(User.id == user_id).with_for_update()).scalar_one()

    def book_for_update(self, book_id):
        return self.session.scalar(select(Book).where(Book.id == book_id).with_for_update())

    def interaction(self, model, user_id, book_id):
        return self.session.scalar(select(model).filter_by(user_id=user_id, book_id=book_id))

    def rows(self, model, user_id):
        query = select(model).where(model.user_id == user_id).order_by(model.updated_at.desc(), model.id.desc())
        return self.session.scalars(query.options(selectinload(model.book).selectinload(Book.authors))).all()

    def recent(self, user_id, limit):
        query = (select(Book).join(RecentView, RecentView.book_id == Book.id)
                 .where(RecentView.user_id == user_id).order_by(RecentView.viewed_at.desc(), Book.id)
                 .limit(limit).options(selectinload(Book.authors)))
        return self.session.scalars(query).all()

    def preferences(self, user_id):
        settings = self.session.get(ReaderSettings, user_id)
        genres = select(UserGenrePreference.genre_id).filter_by(user_id=user_id, is_explicit=True)
        authors = select(PreferredAuthor.author_id).filter_by(user_id=user_id)
        return dict(mode=settings.mode if settings else "balanced",
                    genre_ids=set(self.session.scalars(genres)), author_ids=set(self.session.scalars(authors)))

    def known_ids(self, model, ids):
        return set(self.session.scalars(select(model.id).where(model.id.in_(ids))))

    def preference_choices(self):
        genres = self.session.scalars(select(Genre).order_by(Genre.name)).all()
        authors = self.session.scalars(select(Author).order_by(Author.name)).all()
        return genres, authors

    def save_preferences(self, user_id, genre_ids, author_ids, mode):
        self.lock_reader(user_id)
        if self.known_ids(Genre, genre_ids) != genre_ids or self.known_ids(Author, author_ids) != author_ids:
            raise ValueError("Choose authors and genres from the catalogue.")
        for row in self.session.scalars(select(UserGenrePreference).filter_by(user_id=user_id)):
            if row.genre_id in genre_ids:
                genre_ids.remove(row.genre_id)
                row.is_explicit, row.weight = True, 1.0
            elif row.is_explicit:
                self.session.delete(row)
        self.session.add_all(UserGenrePreference(user_id=user_id, genre_id=i) for i in genre_ids)
        existing = self.preferences(user_id)["author_ids"]
        for author_id in existing - author_ids:
            self.session.delete(self.session.get(PreferredAuthor, (user_id, author_id)))
        self.session.add_all(PreferredAuthor(user_id=user_id, author_id=i) for i in author_ids - existing)
        self.session.merge(ReaderSettings(user_id=user_id, mode=mode))
        self.session.commit()
