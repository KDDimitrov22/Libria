"""Relationship transitions, privacy-filtered discovery and SQL period rankings."""

from sqlalchemy import and_, case, func, or_, select

from extensions import db
from models import Book, User
from models.progression import (
    BookProgress,
    Friendship,
    ReaderBlock,
    ReaderReport,
    ReadingEvent,
    SocialSettings,
    now,
)
from services.progression_service import level_info, period_bounds, stats

FLAGS = ("public_profile", "global_rank", "comparisons", "share_activity")


def settings(uid):
    row = db.session.get(SocialSettings, uid)
    return {f: bool(row and getattr(row, f)) for f in FLAGS}


def blocked_ids(uid):
    return (
        select(ReaderBlock.target_id)
        .where(ReaderBlock.user_id == uid)
        .union(select(ReaderBlock.user_id).where(ReaderBlock.target_id == uid))
    )


def friend_ids(uid):
    return select(
        case((Friendship.low_id == uid, Friendship.high_id), else_=Friendship.low_id)
    ).where(Friendship.accepted.is_(True), or_(Friendship.low_id == uid, Friendship.high_id == uid))


def person(uid, other):
    if uid == other:
        raise ValueError("Choose another reader.")
    user = db.session.scalar(
        select(User).where(
            User.id == other, User.is_active.is_(True), User.id.not_in(blocked_ids(uid))
        )
    )
    if not user:
        raise LookupError("Reader unavailable.")
    return user


def relationship(uid, other):
    return db.session.get(Friendship, tuple(sorted((uid, other))))


def change(uid, other, action, reason=""):
    if uid == other:
        raise ValueError("Choose another reader.")
    # All mutations of either direction acquire the two account locks in ID order.
    ids = db.session.scalars(
        select(User.id)
        .where(User.id.in_([uid, other]), User.is_active.is_(True))
        .order_by(User.id)
        .with_for_update()
    ).all()
    if len(ids) != 2:
        raise LookupError("Reader unavailable.")
    link = relationship(uid, other)
    block = db.session.get(ReaderBlock, (uid, other))
    if action == "unblock":
        if block:
            db.session.delete(block)
    elif action == "report":
        if not isinstance(reason, str) or not 5 <= len(reason.strip()) <= 300:
            raise ValueError("Give a brief reason (5–300 characters).")
        db.session.merge(
            ReaderReport(user_id=uid, target_id=other, reason=reason.strip(), occurred=now())
        )
    elif action == "block":
        if link:
            db.session.delete(link)
        if not block:
            db.session.add(ReaderBlock(user_id=uid, target_id=other))
    else:
        person(uid, other)
        if action == "request" and not link:
            db.session.add(Friendship(low_id=ids[0], high_id=ids[1], sender_id=uid))
        elif action == "request" and link.sender_id == uid and not link.accepted:
            pass
        elif action == "accept" and link and link.sender_id != uid:
            link.accepted = True
        elif link and (
            (action == "remove" and link.accepted)
            or (
                not link.accepted
                and (
                    (action == "cancel" and link.sender_id == uid)
                    or (action == "decline" and link.sender_id != uid)
                )
            )
        ):
            db.session.delete(link)
        else:
            raise ValueError("This friendship action is unavailable.")
    db.session.commit()


def profile(uid, other):
    user = person(uid, other)
    link = relationship(uid, other)
    friend = bool(link and link.accepted)
    flags = settings(other)
    if not friend and not flags["public_profile"]:
        raise LookupError("This profile is private.")
    data = dict(
        id=other, username=user.username, avatar=user.username[:1].upper(), books=[], activity=[]
    )
    if settings(uid)["comparisons"] and flags["comparisons"]:
        summary = stats(other)
        data["stats"] = {
            **level_info(summary["xp"]),
            "completed": summary["books"],
            "pages": summary["pages"],
            "days": summary["days"],
        }
    if friend:
        data["books"] = [
            dict(id=i, title=t)
            for i, t in db.session.execute(
                select(Book.id, Book.title)
                .join(BookProgress)
                .filter(BookProgress.user_id == other, BookProgress.shared.is_(True))
                .order_by(Book.title)
                .limit(100)
            )
        ]
        if flags["share_activity"]:
            data["activity"] = [
                dict(day=str(d), activity=a)
                for d, a in db.session.execute(
                    select(ReadingEvent.day, ReadingEvent.activity)
                    .where(
                        ReadingEvent.user_id == other,
                        ReadingEvent.activity.in_(("completion", "pages")),
                    )
                    .order_by(ReadingEvent.id.desc())
                    .limit(5)
                )
            ]
    return data


def search(uid, name):
    if not isinstance(name, str) or len(name.strip()) > 50:
        raise ValueError("Enter a username of up to 50 characters.")
    if not name.strip():
        return []
    term = name.strip().lower()
    query = (
        select(User)
        .outerjoin(SocialSettings, SocialSettings.user_id == User.id)
        .where(
            User.id != uid,
            User.is_active.is_(True),
            User.id.not_in(blocked_ids(uid)),
            or_(
                func.lower(User.username) == term,
                and_(
                    SocialSettings.public_profile.is_(True),
                    func.lower(User.username).startswith(term, autoescape=True),
                ),
            ),
        )
        .order_by(User.username, User.id)
        .limit(25)
    )
    return db.session.scalars(query).all()


def leaderboard(uid, scope, period, metric, page):
    if (
        scope not in {"friends", "global"}
        or period not in {"week", "month", "all"}
        or metric not in {"xp", "books", "pages", "days"}
    ):
        raise ValueError("Choose a valid ranking.")
    flags = settings(uid)
    if not flags["comparisons"]:
        return [], None, False
    active = ReadingEvent.activity.in_(("pages", "completion"))
    scores = {
        "xp": func.sum(ReadingEvent.xp),
        "pages": func.sum(ReadingEvent.pages),
        "books": func.sum(case((ReadingEvent.activity == "completion", 1), else_=0)),
        "days": func.count(func.distinct(case((active, ReadingEvent.day)))),
    }
    join_on = ReadingEvent.user_id == User.id
    if period != "all":
        join_on = and_(join_on, ReadingEvent.day.between(*period_bounds(period, now().date())))
    query = (
        select(User.id.label("id"), User.username, func.coalesce(scores[metric], 0).label("score"))
        .join(SocialSettings, SocialSettings.user_id == User.id)
        .outerjoin(ReadingEvent, join_on)
        .where(
            User.is_active.is_(True),
            SocialSettings.comparisons.is_(True),
            User.id.not_in(blocked_ids(uid)),
        )
    )
    if scope == "global":
        query = query.where(SocialSettings.global_rank.is_(True))
    else:
        query = query.where(or_(User.id == uid, User.id.in_(friend_ids(uid))))
    totals = query.group_by(User.id, User.username).cte()
    ranked = select(
        totals, func.row_number().over(order_by=(totals.c.score.desc(), totals.c.id)).label("rank")
    ).cte()
    rows = (
        db.session.execute(select(ranked).order_by(ranked.c.rank).offset((page - 1) * 20).limit(21))
        .mappings()
        .all()
    )
    mine = db.session.execute(select(ranked).where(ranked.c.id == uid)).mappings().first()
    return [dict(row) for row in rows[:20]], dict(mine) if mine else None, len(rows) > 20
