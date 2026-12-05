"""Persistent reading journal, personal goals and consent-based social connections."""

from datetime import UTC, date, datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from extensions import db


def now():
    return datetime.now(UTC)


def reader_key():
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)


class BookProgress(db.Model):
    __tablename__ = "book_progress"
    __table_args__ = (CheckConstraint("page >= 0 AND high_water >= page AND total >= high_water"),)
    user_id: Mapped[int] = reader_key()
    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.id", ondelete="CASCADE"), primary_key=True
    )
    total: Mapped[int] = mapped_column(default=0)
    page: Mapped[int] = mapped_column(default=0)
    high_water: Mapped[int] = mapped_column(default=0)
    review: Mapped[str] = mapped_column(Text, default="")
    shared: Mapped[bool] = mapped_column(default=False)


class ReadingGoal(db.Model):
    __tablename__ = "reading_goals"
    __table_args__ = (UniqueConstraint("user_id", "period", "start", "kind", "metric"), CheckConstraint("target > 0"))
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))
    metric: Mapped[str] = mapped_column(String(20))
    period: Mapped[str] = mapped_column(String(8))
    start: Mapped[date]
    end: Mapped[date]
    target: Mapped[int]
    genre_id: Mapped[int | None] = mapped_column(ForeignKey("genres.id", ondelete="SET NULL"))
    joined_goal_id: Mapped[int | None] = mapped_column(
        ForeignKey("reading_goals.id", ondelete="SET NULL"), index=True
    )
    completed: Mapped[bool] = mapped_column(default=False)


class ReadingEvent(db.Model):
    __tablename__ = "reading_events"
    __table_args__ = (
        UniqueConstraint("user_id", "key"),
        CheckConstraint("xp >= 0 AND pages >= 0"),
        Index("ix_events_reader_day", "user_id", "day"),
        Index("ix_events_day_reader", "day", "user_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    book_id: Mapped[int | None] = mapped_column(ForeignKey("books.id", ondelete="SET NULL"))
    goal_id: Mapped[int | None] = mapped_column(ForeignKey("reading_goals.id", ondelete="SET NULL"))
    key: Mapped[str] = mapped_column(String(100))
    activity: Mapped[str] = mapped_column(String(20))
    xp: Mapped[int]
    pages: Mapped[int] = mapped_column(default=0)
    recommended: Mapped[bool] = mapped_column(default=False)
    day: Mapped[date]
    occurred: Mapped[datetime] = mapped_column(db.DateTime(timezone=True), default=now)


class EarnedBadge(db.Model):
    __tablename__ = "earned_badges"
    user_id: Mapped[int] = reader_key()
    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    unlocked: Mapped[datetime] = mapped_column(db.DateTime(timezone=True), default=now)


class SocialSettings(db.Model):
    __tablename__ = "social_settings"
    user_id: Mapped[int] = reader_key()
    public_profile: Mapped[bool] = mapped_column(default=False)
    global_rank: Mapped[bool] = mapped_column(default=False)
    comparisons: Mapped[bool] = mapped_column(default=False)
    share_activity: Mapped[bool] = mapped_column(default=False)


class Friendship(db.Model):
    __tablename__ = "friendships"
    __table_args__ = (CheckConstraint("low_id < high_id"), Index("ix_friend_high", "high_id"))
    low_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    high_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    accepted: Mapped[bool] = mapped_column(default=False)


class ReaderBlock(db.Model):
    __tablename__ = "reader_blocks"
    user_id: Mapped[int] = reader_key()
    target_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )


class ReaderReport(db.Model):
    __tablename__ = "reader_reports"
    user_id: Mapped[int] = reader_key()
    target_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    reason: Mapped[str] = mapped_column(String(300))
    occurred: Mapped[datetime] = mapped_column(db.DateTime(timezone=True), default=now)
