"""Atomic reading events. Writers serialize on the same user row as shelf updates."""

from calendar import monthrange
from datetime import timedelta

from flask import current_app
from sqlalchemy import func, select

from extensions import db
from models import (
    Genre,
    ReadingHistory,
    ReadingStatus,
    RecommendationHistory,
    book_genres,
)
from models.progression import BookProgress, EarnedBadge, ReadingEvent, ReadingGoal, now
from repositories.reader_repository import ReaderRepository

TITLES = [
    (50, "Libria Legend"),
    (40, "Master Reader"),
    (30, "Literary Scholar"),
    (20, "Knowledge Collector"),
    (15, "Story Seeker"),
    (10, "Book Enthusiast"),
    (5, "Literary Explorer"),
    (1, "Novice Reader"),
]
BADGES = (
    ("first_chapter", "First Chapter", "Complete your first book", "✦", "books", 1),
    ("bookworm", "Bookworm", "Complete 10 books", "✧", "books", 10),
    ("library_explorer", "Library Explorer", "Complete 25 books", "◇", "books", 25),
    ("century_reader", "Century Reader", "Complete 100 books", "◆", "books", 100),
    (
        "consistent_reader",
        "Consistent Reader",
        "Read on seven consecutive days",
        "☀",
        "best_streak",
        7,
    ),
    ("dedicated_reader", "Dedicated Reader", "Read on 30 consecutive days", "☼", "best_streak", 30),
    ("genre_explorer", "Genre Explorer", "Finish books from five genres", "❖", "genres", 5),
    ("literary_critic", "Literary Critic", "Review ten completed books", "✎", "reviews", 10),
    (
        "reading_marathon",
        "Reading Marathon",
        "Read 1,000 pages in one calendar month",
        "◈",
        "best_month",
        1000,
    ),
    (
        "recommendation_explorer",
        "Recommendation Explorer",
        "Finish five recommended books",
        "★",
        "recommended",
        5,
    ),
)
GOALS = {
    "week": {"pages": 100, "days": 3},
    "month": {"books": 3, "pages": 500, "genres": 1, "recommended": 1, "genre_books": 1},
    "year": {"books": 12, "genres": 3},
}


def number(value, lower, upper):
    if (
        isinstance(value, bool)
        or not str(value).isascii()
        or not str(value).isdigit()
        or len(str(value)) > 10
    ):
        raise ValueError("Enter a whole number.")
    result = int(value)
    if not lower <= result <= upper:
        raise ValueError(f"Enter a value between {lower} and {upper}.")
    return result


def period_bounds(period, today):
    if period == "week":
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(days=6)
    if period == "month":
        return today.replace(day=1), today.replace(day=monthrange(today.year, today.month)[1])
    if period == "year":
        return today.replace(month=1, day=1), today.replace(month=12, day=31)
    raise ValueError("Choose a calendar period.")


def level_info(total):
    level, earned = 1, total
    while earned >= (needed := round(100 * level**1.25)):
        earned -= needed
        level += 1
    return dict(
        level=level,
        title=next(name for minimum, name in TITLES if level >= minimum),
        xp=total,
        earned=earned,
        remaining=needed - earned,
        required=needed,
        percent=round(100 * earned / needed, 1),
    )


def events(uid):
    return select(ReadingEvent).where(ReadingEvent.user_id == uid)


def reader_level(uid):
    total = db.session.scalar(
        select(func.coalesce(func.sum(ReadingEvent.xp), 0)).filter_by(user_id=uid)
    )
    return level_info(total)


def stats(uid, start=None, end=None):
    query = events(uid)
    if start:
        query = query.where(ReadingEvent.day.between(start, end))
    records = db.session.scalars(query).all()
    books = [r.book_id for r in records if r.activity == "completion" and r.book_id]
    genre_rows = db.session.execute(
        select(book_genres.c.book_id, book_genres.c.genre_id).where(
            book_genres.c.book_id.in_(books)
        )
    ).all()
    days = sorted({r.day for r in records if r.activity in {"completion", "pages"}})
    run = best = 0
    previous = None
    for day in days:
        run = run + 1 if previous and day == previous + timedelta(days=1) else 1
        best = max(best, run)
        previous = day
    months = {}
    for r in records:
        key = (r.day.year, r.day.month)
        months[key] = months.get(key, 0) + r.pages
    return dict(
        xp=sum(r.xp for r in records),
        books=sum(r.activity == "completion" for r in records),
        pages=sum(months.values()),
        days=len(days),
        best_streak=best,
        streak=run if previous and previous >= now().date() - timedelta(days=1) else 0,
        genres=len({g for _, g in genre_rows}),
        best_month=max(months.values(), default=0),
        reviews=sum(r.activity == "review" for r in records),
        sessions=sum(r.activity == "pages" for r in records),
        recommended=sum(r.recommended for r in records),
    )


def journal(uid, key, activity, xp, **fields):
    if db.session.scalar(select(ReadingEvent.id).filter_by(user_id=uid, key=key)):
        return False
    db.session.add(
        ReadingEvent(user_id=uid, key=key, activity=activity, xp=xp, day=now().date(), **fields)
    )
    db.session.flush()
    return True


def reward(name):
    return current_app.config["READING_REWARDS"][name]


def completion(uid, book_id):
    existing = db.session.scalar(events(uid).filter_by(key=f"book:{book_id}"))
    if existing:
        return
    before = reader_level(uid)["level"]
    today = now().date()
    count = db.session.scalar(
        select(func.count())
        .select_from(ReadingEvent)
        .filter_by(user_id=uid, activity="completion", day=today)
    )
    if count >= 5:
        raise ValueError("You can record up to five new completions per UTC day.")
    recommended = db.session.scalar(
        select(RecommendationHistory.id).filter_by(user_id=uid, book_id=book_id).limit(1)
    )
    journal(
        uid,
        f"book:{book_id}",
        "completion",
        reward("completion"),
        book_id=book_id,
        recommended=recommended is not None,
    )
    evaluate(uid)
    after = reader_level(uid)["level"]
    return after if after > before else None


def progress_record(uid, bid):
    book = lock_book(uid, bid)
    record = db.session.get(BookProgress, (uid, bid))
    if record is None:
        record = BookProgress(
            user_id=uid, book_id=bid, page=0, total=0, high_water=0, review="", shared=False
        )
        db.session.add(record)
    return book, record


def lock_book(uid, bid):
    repo = ReaderRepository()
    repo.lock_reader(uid)
    book = repo.book_for_update(bid)
    if not book:
        raise LookupError("Edition unavailable.")
    return book


def log_pages(uid, bid, total, position, unit):
    total = number(total, 1, 10000)
    if unit not in {"page", "percent"}:
        raise ValueError("Choose pages or percentage.")
    n = number(position, 0, 100 if unit == "percent" else total)
    page = total * n // 100 if unit == "percent" else n
    _, record = progress_record(uid, bid)
    if record.total and total != record.total:
        raise ValueError("Use the original page count for this edition.")
    delta = max(0, page - record.high_water)
    today = now().date()
    daily = db.session.scalar(
        select(func.coalesce(func.sum(ReadingEvent.pages), 0)).filter_by(user_id=uid, day=today)
    )
    if delta > 300 or delta + daily > 500:
        raise ValueError("Log up to 300 new pages per session and 500 per UTC day.")
    record.total, record.page = total, page
    record.high_water = max(record.high_water, page)
    if delta:
        previous = db.session.scalar(
            select(func.coalesce(func.sum(ReadingEvent.pages), 0)).filter_by(user_id=uid)
        )
        xp = ((previous + delta) // 50 - previous // 50) * reward("pages")
        journal(uid, f"pages:{bid}:{page}", "pages", xp, book_id=bid, pages=delta)
        shelf = ReaderRepository().interaction(ReadingHistory, uid, bid)
        if not shelf:
            db.session.add(
                ReadingHistory(
                    user_id=uid, book_id=bid, status=ReadingStatus.READING, started_at=now()
                )
            )
        elif shelf.status in {
            ReadingStatus.PAUSED,
            ReadingStatus.WANT_TO_READ,
            ReadingStatus.ABANDONED,
        }:
            shelf.status, shelf.started_at = ReadingStatus.READING, shelf.started_at or now()
        evaluate(uid)
    db.session.commit()


def review_book(uid, bid, text):
    if not isinstance(text, str) or not 20 <= len(text.strip()) <= 2000:
        raise ValueError("Write a review of 20 to 2,000 characters.")
    _, record = progress_record(uid, bid)
    entry = ReaderRepository().interaction(ReadingHistory, uid, bid)
    if not entry or entry.status != ReadingStatus.READ:
        raise ValueError("Complete the book before submitting a review.")
    text = text.strip()
    if len(set(text.casefold().split())) < 3:
        raise ValueError("Describe this book in your own words.")
    if db.session.scalar(
        select(BookProgress.book_id)
        .filter_by(user_id=uid, review=text)
        .where(BookProgress.book_id != bid)
    ):
        raise ValueError("Write a review specific to this edition.")
    record.review = text
    journal(uid, f"review:{bid}", "review", reward("review"), book_id=bid)
    evaluate(uid)
    db.session.commit()


def goal_count(uid, goal):
    if goal.metric in {"genres", "genre_books"}:
        joined = (
            select(book_genres.c.genre_id)
            .join(ReadingEvent, ReadingEvent.book_id == book_genres.c.book_id)
            .where(ReadingEvent.user_id == uid, ReadingEvent.activity == "completion")
        )
        current = joined.where(ReadingEvent.day.between(goal.start, goal.end))
        if goal.metric == "genre_books":
            return len(
                db.session.scalars(current.where(book_genres.c.genre_id == goal.genre_id)).all()
            )
        before = set(db.session.scalars(joined.where(ReadingEvent.day < goal.start)))
        return len(set(db.session.scalars(current)) - before)
    return stats(uid, goal.start, goal.end)[goal.metric]


def active_goals(uid):
    today = now().date()
    return db.session.scalars(
        select(ReadingGoal)
        .filter_by(user_id=uid)
        .where(ReadingGoal.start <= today, ReadingGoal.end >= today)
        .order_by(ReadingGoal.id)
    ).all()


def save_goal(uid, kind, period, metric, target, genre_id=None, joined_goal_id=None):
    ReaderRepository().lock_reader(uid)
    if (
        kind not in {"goal", "challenge"}
        or metric not in GOALS.get(period, {})
        or (kind == "challenge" and period != "month")
    ):
        raise ValueError("Choose an available goal or monthly challenge.")
    target = number(target, 1, 7 if metric == "days" else 100000)
    if metric == "genre_books":
        genre_id = number(genre_id, 1, 2147483647)
        if not db.session.get(Genre, genre_id):
            raise ValueError("Choose a catalogue genre.")
    else:
        genre_id = None
    start, end = period_bounds(period, now().date())
    goal = db.session.scalar(
        select(ReadingGoal).filter_by(
            user_id=uid, start=start, period=period, metric=metric, kind=kind
        )
    )
    if not goal:
        goal = ReadingGoal(
            user_id=uid, kind=kind, period=period, metric=metric, start=start, end=end
        )
        db.session.add(goal)
    elif goal.completed:
        if goal.target == target and goal.genre_id == genre_id:
            return
        raise ValueError("This goal is complete. Choose another goal.")
    goal.target, goal.genre_id = target, genre_id
    if joined_goal_id is not None:
        goal.joined_goal_id = joined_goal_id
    evaluate(uid)
    db.session.commit()


def evaluate(uid):
    summary = stats(uid)
    today = now().date()
    if summary["streak"] == 7 and db.session.scalar(
        events(uid)
        .where(ReadingEvent.day == today, ReadingEvent.activity.in_(("completion", "pages")))
        .limit(1)
    ):
        journal(uid, f"streak:{today - timedelta(days=6)}", "streak", reward("streak"))
    for code, _, _, _, metric, target in BADGES:
        if summary[metric] >= target and not db.session.get(EarnedBadge, (uid, code)):
            db.session.add(EarnedBadge(user_id=uid, code=code))
    for goal in active_goals(uid):
        if not goal.completed and goal_count(uid, goal) >= goal.target:
            goal.completed = True
            if goal.period == "week" or goal.kind == "challenge":
                kind = "week" if goal.period == "week" else "challenge"
                journal(uid, f"{kind}:{goal.start}", kind, reward(kind), goal_id=goal.id)


def gallery(uid):
    summary = stats(uid)
    earned = {
        b.code: b.unlocked.isoformat()
        for b in db.session.scalars(select(EarnedBadge).filter_by(user_id=uid))
    }
    return [
        dict(
            code=code,
            name=name,
            description=desc,
            icon=icon,
            target=target,
            progress=target if code in earned else min(target, summary[metric]),
            unlocked=earned.get(code),
        )
        for code, name, desc, icon, metric, target in BADGES
    ]
