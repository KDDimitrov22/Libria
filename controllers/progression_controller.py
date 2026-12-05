"""Browser and bearer-authenticated entrances to the reader's journal."""

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from controllers.api import api
from extensions import db
from services import reading_space
from services.progression_service import reader_level as level

journal_bp = Blueprint("journal", __name__, url_prefix="/journal")


@journal_bp.app_template_global()
def reader_level():
    return level(current_user.id)


def valid_map(data):
    if (
        not isinstance(data, dict)
        or len(data) > 12
        or any(
            not isinstance(v, (str, int)) or isinstance(v, bool) or len(str(v)) > 2000
            for v in data.values()
        )
    ):
        raise ValueError("Invalid reading request.")
    return data


def apply_action(uid, data):
    data = valid_map(data)
    action = data.get("action")
    if not isinstance(action, str):
        raise ValueError("Choose a reading action.")
    fields = {
        "pages": {"book", "total", "position", "unit"},
        "review": {"book", "text"},
        "goal": {"kind", "period", "metric", "target", "genre"},
        "join": {"goal"},
        "privacy": {"public_profile", "global_rank", "comparisons", "share_activity"},
        "report": {"reader", "reason"},
        "share": {"book", "enabled"},
    }
    if set(data) - {"action"} - fields.get(action, {"reader"}):
        raise ValueError("Unexpected action fields.")
    reading_space.execute(uid, action, data)
    return level(uid)


def read(uid):
    try:
        return reading_space.document(uid, valid_map(request.args.to_dict()))
    except ValueError as exc:
        abort(400, str(exc))
    except LookupError as exc:
        abort(404, str(exc))


@api.get("/journal")
def journal_view():
    return read(g.reader_id)


@api.post("/journal/actions")
def journal_action():
    try:
        return {"level": apply_action(g.reader_id, request.get_json())}
    except (ValueError, LookupError) as exc:
        db.session.rollback()
        abort(404 if isinstance(exc, LookupError) else 400, str(exc))


@journal_bp.route("", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        try:
            values = request.form.to_dict()
            values.pop("csrf_token", None)
            apply_action(current_user.id, values)
        except (ValueError, LookupError) as exc:
            db.session.rollback()
            flash(str(exc), "error")
        else:
            flash("Saved.", "success")
        query = request.args.to_dict()
        if request.form.get("action") in ("block", "remove"):
            query = {"view": "friends"}
        return redirect(url_for("journal.index", **query), code=303)
    return render_template("journal/index.html", journal=read(current_user.id))
