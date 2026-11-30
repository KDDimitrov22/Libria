"""Input validation helpers shared by controllers and services."""

from __future__ import annotations

import re


_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,50}$")


def normalize_email(value: str) -> str:
    """Normalize and validate an email address without requiring extra packages."""
    email = value.strip().casefold()
    if len(email) > 254 or not _EMAIL_PATTERN.fullmatch(email):
        raise ValueError("Enter a valid email address.")
    return email


def normalize_username(value: str) -> str:
    """Normalize and validate a username accepted by Libria."""
    username = value.strip()
    if not _USERNAME_PATTERN.fullmatch(username):
        raise ValueError("Username must be 3–50 letters, numbers, or underscores.")
    return username


def validate_password(value: str) -> None:
    """Apply the initial password policy before password hashing."""
    if len(value) < 12:
        raise ValueError("Password must contain at least 12 characters.")

