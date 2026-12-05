"""Authenticated cover scanning and confirmation routes."""
from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from services import recognition_service
from services.book_service import BookService
from repositories.recognition_repository import scan_history

recognition_bp = Blueprint("recognition", __name__, url_prefix="/recognition")


@recognition_bp.route("", methods=["GET", "POST"])
@login_required
def scan():
    def render(**context):
        page = max(1, min(10000000, request.args.get("page", 1, type=int)))
        return render_template("recognition/scan.html",
                               history=scan_history(current_user.id, page),
                               examples=BookService().browse(per_page=3).books, **context)

    if request.method == "GET":
        if "scan" in request.args:
            try:
                record = recognition_service.get_scan(request.args.get("scan", type=int), current_user.id)
            except LookupError:
                abort(404)
            if record.is_confirmed and record.matched_book_id:
                return redirect(url_for("books.detail", book_id=record.matched_book_id))
            return render(scan=record)
        return render()
    upload = request.files.get("cover") or request.files.get("camera")
    if not upload:
        return render(error="Choose a cover photograph."), 400
    try:
        from ai.computer_vision.cover import MAX_BYTES
        record, warnings = recognition_service.recognize(upload.stream.read(MAX_BYTES + 1), current_user.id)
    except ValueError as exc:
        return render(error=str(exc)), 400
    except (ImportError, RuntimeError):
        return render(error="Recognition is currently unavailable."), 503
    return render(scan=record, warnings=warnings)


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
