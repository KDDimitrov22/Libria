"""Authenticated cover scanning and confirmation routes."""
from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from services import recognition_service

recognition_bp = Blueprint("recognition", __name__, url_prefix="/recognition")


@recognition_bp.route("", methods=["GET", "POST"])
@login_required
def scan():
    template = "recognition/scan.html"
    if request.method == "GET":
        return render_template(template)
    upload = request.files.get("cover") or request.files.get("camera")
    if not upload:
        return render_template(template, error="Choose a cover photograph."), 400
    try:
        from ai.computer_vision.cover import MAX_BYTES
        record, warnings = recognition_service.recognize(upload.stream.read(MAX_BYTES + 1), current_user.id)
    except ValueError as exc:
        return render_template(template, error=str(exc)), 400
    except (ImportError, RuntimeError):
        return render_template(template, error="Recognition is currently unavailable."), 503
    return render_template(template, scan=record, warnings=warnings)


@recognition_bp.post("/<int:scan_id>/confirm")
@login_required
def confirm(scan_id):
    book_id = request.form.get("book_id", type=int)
    try:
        recognition_service.confirm(scan_id, book_id, current_user.id)
    except LookupError:
        abort(404)
    except ValueError:
        abort(400)
    return redirect(url_for("books.detail", book_id=book_id))
