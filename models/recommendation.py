"""Recommendation delivery and feedback history."""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Enum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.mixins import TimestampMixin

if TYPE_CHECKING:
    from models.book import Book
    from models.ml_model import MLModel
    from models.user import User


class RecommendationFeedback(enum.Enum):
    """Explicit feedback following a delivered recommendation."""

    NOT_PROVIDED = "not_provided"
    DISMISSED = "dismissed"
    SAVED = "saved"
    LIKED = "liked"


class RecommendationHistory(TimestampMixin, db.Model):
    """A recommended book, its rank and subsequent feedback."""

    __tablename__ = "recommendation_history"
    __table_args__ = (
        UniqueConstraint("user_id", "book_id", "batch_id", name="uq_recommendation_history_batch"),
        CheckConstraint("rank > 0", name="ck_recommendation_history_rank"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True, nullable=False)
    ml_model_id: Mapped[int | None] = mapped_column(ForeignKey("ml_models.id", ondelete="SET NULL"), index=True)
    batch_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    rank: Mapped[int] = mapped_column(nullable=False)
    score: Mapped[float | None]
    explanation: Mapped[str | None] = mapped_column(Text)
    feedback: Mapped[RecommendationFeedback] = mapped_column(
        Enum(RecommendationFeedback, name="recommendation_feedback"),
        default=RecommendationFeedback.NOT_PROVIDED,
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="recommendations")
    book: Mapped["Book"] = relationship(back_populates="recommendations")
    ml_model: Mapped["MLModel | None"] = relationship()
