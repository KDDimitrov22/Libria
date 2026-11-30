"""Authentication and profile business workflows."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError

from extensions import db
from models.user import User
from repositories.user_repository import UserRepository
from utils.validators import normalize_email, normalize_username, validate_password


class AuthenticationError(Exception):
    """Raised when supplied credentials cannot authenticate an account."""


class DuplicateAccountError(Exception):
    """Raised when a username or email is already registered."""


class AuthService:
    """Coordinate validation, account persistence and password verification."""

    def __init__(self, repository: UserRepository | None = None) -> None:
        self._repository = repository or UserRepository(db.session)

    def register(self, *, username: str, email: str, password: str) -> User:
        """Create a standard user account after validating unique identity fields."""
        normalized_username = normalize_username(username)
        normalized_email = normalize_email(email)
        validate_password(password)

        if self._repository.get_by_username(normalized_username):
            raise DuplicateAccountError("That username is already in use.")
        if self._repository.get_by_email(normalized_email):
            raise DuplicateAccountError("That email address is already registered.")

        user = User(username=normalized_username, email=normalized_email)
        user.set_password(password)
        try:
            return self._repository.save(user)
        except IntegrityError as exc:
            # A unique database constraint remains the authoritative protection
            # against concurrent registrations.
            raise DuplicateAccountError("That username or email is already registered.") from exc

    def authenticate(self, *, email: str, password: str) -> User:
        """Return an active user with valid credentials, or raise a generic error."""
        user = self._repository.get_by_email(normalize_email(email))
        if user is None or not user.is_active or not user.check_password(password):
            raise AuthenticationError("Invalid email address or password.")
        return user

    def update_profile(
        self,
        user: User,
        *,
        first_name: str | None,
        last_name: str | None,
        bio: str | None,
    ) -> User:
        """Persist optional profile fields for the currently authenticated user."""
        user.first_name = self._optional_text(first_name, 100)
        user.last_name = self._optional_text(last_name, 100)
        user.bio = self._optional_text(bio, 1000)
        return self._repository.save(user)

    @staticmethod
    def _optional_text(value: str | None, maximum_length: int) -> str | None:
        cleaned = (value or "").strip()
        if len(cleaned) > maximum_length:
            raise ValueError(f"This field must contain at most {maximum_length} characters.")
        return cleaned or None

