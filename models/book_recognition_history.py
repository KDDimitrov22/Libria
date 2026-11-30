"""Audit trail for user-uploaded book recognition attempts."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.mixins import TimestampMixin

if TYPE_CHECKING:
    from models.book import Book
    from models.user import User


class BookRecognitionHistory(TimestampMixin, db.Model):
    """Input and result metadata for a book-recognition attempt."""

    __tablename__ = "book_recognition_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    matched_book_id: Mapped[int | None] = mapped_column(ForeignKey("books.id", ondelete="SET NULL"), index=True)
    image_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    ocr_text: Mapped[str | None] = mapped_column(Text)
    candidates: Mapped[dict[str, Any] | list[dict[str, Any]] | None] = mapped_column(JSON)
    confidence: Mapped[float | None]
    is_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    user: Mapped["User"] = relationship(back_populates="recognition_history")
    matched_book: Mapped["Book | None"] = relationship()
