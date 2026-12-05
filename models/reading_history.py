"""Reading-state model."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.mixins import TimestampMixin

if TYPE_CHECKING:
    from models.book import Book
    from models.user import User


class ReadingStatus(enum.Enum):
    """A user's current reading state for a book."""

    WANT_TO_READ = "want_to_read"
    READING = "reading"
    READ = "read"
    PAUSED = "paused"
    ABANDONED = "abandoned"


class ReadingHistory(TimestampMixin, db.Model):
    """A user's state and progress for one book."""

    __tablename__ = "reading_history"
    __table_args__ = (UniqueConstraint("user_id", "book_id", name="uq_reading_history_user_book"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True, nullable=False)
    status: Mapped[ReadingStatus] = mapped_column(
        Enum(ReadingStatus, name="reading_status"), default=ReadingStatus.WANT_TO_READ, nullable=False, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship(back_populates="reading_history")
    book: Mapped["Book"] = relationship(back_populates="reading_history")
