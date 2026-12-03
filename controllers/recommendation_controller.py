"""Reader-facing recommendations."""
from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required
from services.discovery_service import recommendations_for_display

recommendation_bp = Blueprint("recommendations", __name__, url_prefix="/recommendations")


@recommendation_bp.get("")
@login_required
def index():
    size = request.args.get("limit", "10")
    if size not in {"5", "10"}:
        abort(400)
    picks, error = recommendations_for_display(current_user.id, int(size))
    return render_template("recommendations/index.html", picks=picks, error=error, size=size)
