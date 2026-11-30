"""Persistence operations for user accounts."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.user import User


class UserRepository:
    """Keep account-specific database queries outside the service layer."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, user_id: int) -> User | None:
        """Return an account by its primary key."""
        return self._session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Return an account by its normalized email address."""
        statement = select(User).where(User.email == email)
        return self._session.scalar(statement)

    def get_by_username(self, username: str) -> User | None:
        """Return an account by its normalized username."""
        statement = select(User).where(User.username == username)
        return self._session.scalar(statement)

    def save(self, user: User) -> User:
        """Persist an account and return it with database-generated fields."""
        try:
            self._session.add(user)
            self._session.commit()
            self._session.refresh(user)
        except IntegrityError:
            self._session.rollback()
            raise
        return user

