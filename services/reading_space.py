"""Shared reading-space views and validated commands for browser and native clients."""

from datetime import UTC

from sqlalchemy import func, or_, select

from extensions import db
from models import Book, Genre, User, UserGenrePreference, book_genres
from models.progression import (
    BookProgress,
    Friendship,
    ReaderBlock,
    ReadingEvent,
    ReadingGoal,
    SocialSettings,
    now,
)
from repositories.reader_repository import ReaderRepository
from services import progression_service as progress
from services import social_service as social

SECTIONS = {
    "overview": "Reading journal",
    "badges": "Achievements",
    "goals": "Goals and challenges",
    "friends": "Friends",
    "rankings": "Leaderboards",
    "privacy": "Privacy",
}
METRICS = {
    "books": "Books completed",
    "days": "Reading days",
    "pages": "Pages read",
    "genres": "New genres explored",
    "recommended": "Recommended books completed",
    "genre_books": "Books in your chosen genre",
    "xp": "Experience points",
}


def field(key, label, value="", choices=None):
    return dict(
        key=key,
        label=label,
        value=str(value),
        choices=[dict(value=str(v), label=l) for v, l in (choices or [])],
    )


def form(label, action, fixed=None, fields=()):
    return dict(label=label, action=action, fixed=fixed or {}, fields=list(fields))


def link(label, view, **params):
    return dict(label=label, params={"view": view, **params})


def panel(title, lines=(), links=(), forms=(), table=None):
    return dict(
        title=title,
        lines=list(lines),
        links=list(links),
        forms=list(forms),
        table=table,
    )


def bounded_id(value):
    return progress.number(value, 1, 2147483647)


def book_panel(uid, bid):
    book = db.session.get(Book, bid)
    if not book:
        raise LookupError("Edition unavailable.")
    row = db.session.get(BookProgress, (uid, bid))
    page, total = (row.page, row.total) if row else (0, 0)
    return panel(
        book.title,
        [f"Current page: {page} of {total or 'unknown'}"],
        forms=[
            form(
                "Save progress",
                "pages",
                {"book": bid},
                [
                    field("total", "Pages in this edition", total or ""),
                    field(
                        "unit",
                        "Measure",
                        "page",
                        [("page", "Page"), ("percent", "Percentage")],
                    ),
                    field("position", "Current position", page),
                ],
            ),
            form(
                "Save review",
                "review",
                {"book": bid},
                [
                    field(
                        "text",
                        "Private review after completion",
                        row.review if row else "",
                    )
                ],
            ),
            form(
                "Stop sharing"
                if row and row.shared
                else "Share this edition with friends",
                "share",
                {"book": bid, "enabled": "no" if row and row.shared else "yes"},
            ),
        ],
    )


def goal_panel(uid, goal, join=False):
    count = progress.goal_count(goal.user_id, goal)
    name = METRICS[goal.metric]
    if goal.genre_id:
        genre = db.session.get(Genre, goal.genre_id)
        if genre:
            name += " · " + genre.name
    bonus = (
        progress.reward("challenge")
        if goal.kind == "challenge"
        else progress.reward("week")
        if goal.period == "week"
        else 0
    )
    data = {
        "kind": goal.kind,
        "metric": goal.metric,
        "period": goal.period,
        "genre": goal.genre_id or "",
    }
    forms = []
    if join:
        forms.append(form("Join this challenge", "join", {"goal": goal.id}))
    elif not goal.completed:
        forms.append(
            form(
                "Adjust target", "goal", data, [field("target", "Target", goal.target)]
            )
        )
    links = []
    if not join and goal.kind == "challenge":
        group = goal.joined_goal_id or goal.id
        peers = db.session.execute(
            select(User.id, User.username)
            .join(ReadingGoal, ReadingGoal.user_id == User.id)
            .join(SocialSettings, SocialSettings.user_id == User.id)
            .where(
                User.id.in_(social.friend_ids(uid)),
                SocialSettings.share_activity.is_(True),
                or_(ReadingGoal.id == group, ReadingGoal.joined_goal_id == group),
            )
        ).all()
        links = [
            link("Reading alongside " + username, "friend", reader=rid)
            for rid, username in peers
        ]
    return panel(
        name,
        [
            f"{goal.period.title()} {goal.kind} · {goal.start} – {goal.end}",
            f"Target: {goal.target}"
            if join
            else f"{count} / {goal.target}"
            + (" · Completed" if goal.completed else ""),
            f"{bonus} XP bonus, once per period" if bonus else "Personal goal",
        ],
        links=links,
        forms=forms,
    )


def goal_panels(uid):
    forms = []
    for period, metrics in progress.GOALS.items():
        choices = [(m, METRICS[m]) for m in metrics if m != "genre_books"]
        forms.append(
            form(
                f"Set {period} goal",
                "goal",
                {"kind": "goal", "period": period},
                [
                    field("metric", "Measure", choices[0][0], choices),
                    field("target", "Target", metrics[choices[0][0]]),
                ],
            )
        )
    choices = [(m, METRICS[m]) for m in progress.GOALS["month"] if m != "genre_books"]
    forms.append(
        form(
            "Join monthly challenge",
            "goal",
            {"kind": "challenge", "period": "month"},
            [
                field("metric", "Challenge", choices[0][0], choices),
                field("target", "Target", 3),
            ],
        )
    )
    finished = (
        select(book_genres.c.genre_id, func.count().label("n"))
        .join(ReadingEvent, ReadingEvent.book_id == book_genres.c.book_id)
        .where(ReadingEvent.user_id == uid, ReadingEvent.activity == "completion")
        .group_by(book_genres.c.genre_id)
        .subquery()
    )
    genres = db.session.execute(
        select(Genre.id, Genre.name)
        .outerjoin(finished, finished.c.genre_id == Genre.id)
        .outerjoin(
            UserGenrePreference,
            (UserGenrePreference.genre_id == Genre.id)
            & (UserGenrePreference.user_id == uid),
        )
        .order_by(
            UserGenrePreference.id.is_(None),
            func.coalesce(finished.c.n, 0).desc(),
            Genre.name,
        )
    ).all()
    if genres:
        forms.append(
            form(
                "Start genre challenge",
                "goal",
                {"kind": "challenge", "period": "month", "metric": "genre_books"},
                [
                    field(
                        "genre",
                        "Genre (ordered by preferences and completed reading)",
                        genres[0][0],
                        genres,
                    ),
                    field("target", "Books", 1),
                ],
            )
        )
    return [
        panel("Choose your own pace", forms=forms),
        *[goal_panel(uid, g) for g in progress.active_goals(uid)],
    ]


def friend_panels(uid, name):
    panels = [
        panel(
            "Find a reader",
            forms=[
                form(
                    "Search",
                    "navigate",
                    {"view": "friends"},
                    [field("name", "Username", name)],
                )
            ],
        )
    ]
    found = social.search(uid, name)
    if name and not found:
        panels.append(panel("No matching readers"))
    for user in found:
        rid = user.id
        actions = (
            []
            if social.relationship(uid, rid)
            else [form("Send friend request", "request", {"reader": rid})]
        )
        actions.extend(
            [
                form("Block reader", "block", {"reader": rid}),
                form(
                    "Report a concern",
                    "report",
                    {"reader": rid},
                    [field("reason", "Reason (private to administrators)")],
                ),
            ]
        )
        panels.append(
            panel(
                user.username,
                forms=actions,
                links=[link("View profile", "friend", reader=rid)]
                if social.settings(rid)["public_profile"]
                else [],
            )
        )
    links = db.session.scalars(
        select(Friendship)
        .where(or_(Friendship.low_id == uid, Friendship.high_id == uid))
        .order_by(Friendship.low_id, Friendship.high_id)
    ).all()
    if not links:
        panels.append(panel("No friendships or requests yet"))
    for relation in links:
        other = relation.high_id if uid == relation.low_id else relation.low_id
        reader = db.session.get(User, other)
        if not reader or not reader.is_active:
            continue
        fixed = {"reader": other}
        if relation.accepted:
            p = social.profile(uid, other)
            lines = []
            if "stats" in p:
                s = p["stats"]
                lines.append(
                    f"Level {s['level']} · {s['title']} · {s['xp']} XP · {s['completed']} completed"
                )
            lines += [f"{a['day']} · {a['activity']}" for a in p["activity"][:1]]
            panels.append(
                panel(
                    p["avatar"] + " · " + p["username"],
                    lines,
                    [link("Profile and comparison", "friend", reader=other)],
                    [
                        form("Remove friend", "remove", fixed),
                        form("Block reader", "block", fixed),
                    ],
                )
            )
        elif relation.sender_id == uid:
            panels.append(
                panel(
                    reader.username,
                    ["Request sent"],
                    forms=[form("Cancel request", "cancel", fixed)],
                )
            )
        else:
            panels.append(
                panel(
                    reader.username,
                    ["Incoming request"],
                    forms=[
                        form("Accept", "accept", fixed),
                        form("Decline", "decline", fixed),
                        form("Block", "block", fixed),
                    ],
                )
            )
    return panels


def profile_panels(uid, other):
    p = social.profile(uid, other)
    fixed = {"reader": other}
    panels = [
        panel(
            p["avatar"] + " · " + p["username"],
            forms=[
                form("Block reader", "block", fixed),
                form(
                    "Report a concern",
                    "report",
                    fixed,
                    [field("reason", "Reason (private to administrators)")],
                ),
            ],
        )
    ]
    if "stats" in p:
        s = p["stats"]
        mine = progress.stats(uid)
        panels.append(
            panel(
                "Reading comparison",
                table={
                    "headers": ["Measure", "You", p["username"]],
                    "rows": [
                        ["Title", progress.level_info(mine["xp"])["title"], s["title"]],
                        ["Level", progress.level_info(mine["xp"])["level"], s["level"]],
                        ["XP", mine["xp"], s["xp"]],
                        ["Books completed", mine["books"], s["completed"]],
                        ["Pages read", mine["pages"], s["pages"]],
                        ["Reading days", mine["days"], s["days"]],
                    ],
                },
            )
        )
    panels.append(
        panel(
            "Shared editions",
            [] if p["books"] else ["No editions shared with you."],
            links=[link(b["title"], "book", book=b["id"]) for b in p["books"]],
        )
    )
    if p["activity"]:
        panels.append(
            panel(
                "Recent activity",
                [f"{a['day']} · {a['activity']}" for a in p["activity"]],
            )
        )
    relation = social.relationship(uid, other)
    if relation and relation.accepted and social.settings(other)["share_activity"]:
        panels.extend(
            goal_panel(uid, g, True)
            for g in progress.active_goals(other)
            if g.kind == "challenge"
        )
    return panels


def ranking_panels(uid, data):
    scope, period, metric = (
        data.get("scope", "friends"),
        data.get("period", "week"),
        data.get("metric", "xp"),
    )
    page = progress.number(data.get("page", 1), 1, 100000)
    rows, mine, more = social.leaderboard(uid, scope, period, metric, page)
    params = dict(scope=scope, period=period, metric=metric)
    options = lambda values: [(v, v.title()) for v in values]
    navigation = []
    if page > 1:
        navigation.append(link("Previous", "rankings", page=page - 1, **params))
    if more:
        navigation.append(link("Next", "rankings", page=page + 1, **params))
    return [
        panel(
            "Choose a leaderboard",
            forms=[
                form(
                    "Show rankings",
                    "navigate",
                    {"view": "rankings"},
                    [
                        field("scope", "Group", scope, options(["friends", "global"])),
                        field(
                            "period",
                            "Period",
                            period,
                            options(["week", "month", "all"]),
                        ),
                        field(
                            "metric",
                            "Measure",
                            metric,
                            [(m, METRICS[m]) for m in ("xp", "books", "pages", "days")],
                        ),
                    ],
                )
            ],
        ),
        panel(
            METRICS[metric],
            [
                f"Your rank: {mine['rank']} · {mine['score']}"
                if mine
                else "You are outside this ranking. See Privacy to participate."
            ],
            navigation,
            table={
                "headers": ["Rank", "Reader", "Score"],
                "rows": [
                    [
                        r["rank"],
                        r["username"] + (" (you)" if r["id"] == uid else ""),
                        r["score"],
                    ]
                    for r in rows
                ],
            },
        ),
    ]


def document(uid, data):
    view = data.get("view", "overview")
    level = progress.reader_level(uid)
    if view == "overview":
        summary = progress.stats(uid)
        current = progress.stats(uid, *progress.period_bounds("month", now().date()))
        page = progress.number(data.get("page", 1), 1, 100000)
        recent = db.session.scalars(
            progress.events(uid)
            .order_by(ReadingEvent.id.desc())
            .offset((page - 1) * 25)
            .limit(26)
        ).all()
        links = []
        if page > 1:
            links.append(link("Newer events", view, page=page - 1))
        if len(recent) > 25:
            links.append(link("Older events", view, page=page + 1))
        panels = [
            panel(
                "My reading",
                [
                    f"{summary['books']} editions completed · {summary['pages']} pages logged",
                    f"{summary['streak']} day streak · {summary['sessions']} page sessions",
                    f"This month: {current['pages']} pages · {current['books']} completions · {current['days']} active days",
                ],
            ),
            panel(
                "Experience history",
                ["Your first reading activity will appear here."] if not recent else [],
                links,
                table={
                    "headers": ["UTC time", "Activity", "Book / goal", "XP"],
                    "rows": [
                        [
                            (
                                r.occurred.astimezone(UTC)
                                if r.occurred.tzinfo
                                else r.occurred
                            ).strftime("%Y-%m-%d %H:%M"),
                            r.activity,
                            (
                                db.session.get(Book, r.book_id).title
                                if r.book_id
                                else f"Goal {r.goal_id}"
                                if r.goal_id
                                else "—"
                            ),
                            r.xp,
                        ]
                        for r in recent[:25]
                    ],
                },
            ),
        ]
    elif view == "book":
        panels = [book_panel(uid, bounded_id(data.get("book")))]
    elif view == "goals":
        panels = goal_panels(uid)
    elif view == "badges":
        panels = [
            panel(
                b["icon"] + " " + b["name"],
                [
                    b["description"],
                    f"{b['progress']} / {b['target']}",
                    "Unlocked " + b["unlocked"][:10]
                    if b["unlocked"]
                    else "In progress",
                ],
            )
            for b in progress.gallery(uid)
        ]
    elif view == "friends":
        panels = friend_panels(uid, data.get("name", ""))
    elif view == "friend":
        panels = profile_panels(uid, bounded_id(data.get("reader")))
    elif view == "rankings":
        panels = ranking_panels(uid, data)
    elif view == "privacy":
        flags = social.settings(uid)
        labels = [
            "Public profile and prefix search",
            "Global leaderboard participation",
            "Allow social comparisons",
            "Share recent activity and challenges with friends",
        ]
        panels = [
            panel(
                "Your privacy",
                [
                    "Private accounts can be found by exact username. Choose individual books to share on their progress page."
                ],
                forms=[
                    form(
                        "Save privacy",
                        "privacy",
                        fields=[
                            field(
                                k,
                                l,
                                "yes" if flags[k] else "no",
                                [("no", "Off"), ("yes", "On")],
                            )
                            for k, l in zip(social.FLAGS, labels)
                        ],
                    )
                ],
            )
        ]
        for reader in db.session.scalars(
            select(User)
            .join(ReaderBlock, ReaderBlock.target_id == User.id)
            .where(ReaderBlock.user_id == uid)
        ):
            panels.append(
                panel(
                    reader.username,
                    forms=[form("Unblock", "unblock", {"reader": reader.id})],
                )
            )
    else:
        raise ValueError("Unknown reading view.")
    return dict(
        view=view,
        title=SECTIONS.get(
            view, "Reading profile" if view == "friend" else "Book journal"
        ),
        level=level,
        navigation=[link(label, key) for key, label in SECTIONS.items()],
        panels=panels,
    )


def execute(uid, action, data):
    if action == "pages":
        progress.log_pages(
            uid,
            bounded_id(data.get("book")),
            data.get("total"),
            data.get("position"),
            data.get("unit"),
        )
    elif action == "review":
        progress.review_book(uid, bounded_id(data.get("book")), data.get("text"))
    elif action == "share":
        _, record = progress.progress_record(uid, bounded_id(data.get("book")))
        record.shared = boolean(data.get("enabled"))
        db.session.commit()
    elif action == "goal":
        progress.save_goal(
            uid,
            data.get("kind"),
            data.get("period"),
            data.get("metric"),
            data.get("target"),
            data.get("genre"),
        )
    elif action == "join":
        goal = db.session.get(ReadingGoal, bounded_id(data.get("goal")))
        if (
            not goal
            or goal.kind != "challenge"
            or not goal.start <= now().date() <= goal.end
        ):
            raise LookupError("Challenge unavailable.")
        rel = social.relationship(uid, goal.user_id)
        if (
            not rel
            or not rel.accepted
            or not social.settings(goal.user_id)["share_activity"]
        ):
            raise LookupError("Challenge unavailable.")
        progress.save_goal(
            uid,
            goal.kind,
            goal.period,
            goal.metric,
            goal.target,
            goal.genre_id,
            goal.joined_goal_id or goal.id,
        )
    elif action == "privacy":
        ReaderRepository().lock_reader(uid)
        flags = {k: boolean(data.get(k)) for k in social.FLAGS}
        db.session.merge(SocialSettings(user_id=uid, **flags))
        db.session.commit()
    elif action in {
        "request",
        "accept",
        "decline",
        "cancel",
        "remove",
        "block",
        "unblock",
        "report",
    }:
        social.change(
            uid, bounded_id(data.get("reader")), action, data.get("reason", "")
        )
    else:
        raise ValueError("Unknown reading action.")


def boolean(value):
    if value not in ("yes", "no"):
        raise ValueError("Choose On or Off.")
    return value == "yes"
