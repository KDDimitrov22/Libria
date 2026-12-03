"""Issue a random credential once and store only its SHA-256 digest."""
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import secrets

from sqlalchemy import delete, select
from sqlalchemy.orm import joinedload

from extensions import db
from models.api_token import ApiToken

LIFETIME = timedelta(days=7)


def fingerprint(value: str) -> str:
    return sha256(value.encode("ascii")).hexdigest()


def issue(user_id: int) -> dict:
    now = datetime.now(UTC)
    value = secrets.token_urlsafe(32)
    db.session.execute(delete(ApiToken).where(ApiToken.expires_at <= now)
                       .execution_options(synchronize_session="fetch"))
    db.session.add(ApiToken(digest=fingerprint(value), user_id=user_id, expires_at=now + LIFETIME))
    db.session.commit()
    return dict(access_token=value, token_type="Bearer", expires_in=int(LIFETIME.total_seconds()))


def resolve(value: str) -> ApiToken | None:
    token = db.session.scalar(select(ApiToken).options(joinedload(ApiToken.user)).where(
        ApiToken.digest == fingerprint(value), ApiToken.expires_at > datetime.now(UTC)))
    return token if token and token.user.is_active else None


def revoke(token: ApiToken) -> None:
    db.session.delete(token)
    db.session.commit()
