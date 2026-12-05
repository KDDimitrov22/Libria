"""Authenticated personal library and reader preference routes."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from services.reader_service import ReaderService

reader_bp = Blueprint("reader", __name__, url_prefix="/library")


@reader_bp.get("")
@login_required
def library():
    return render_template("library/index.html", library=ReaderService().library(current_user.id))


def _update(book_id, method, field, message):
    try:
        reached_level = method(current_user.id, book_id, request.form.get(field))
    except LookupError:
        abort(404)
    except ValueError as exc:
        flash(str(exc), "error")
    else:
        flash(message, "success")
        if reached_level:
            flash(f"Congratulations on reaching level {reached_level}!", "success")
    return redirect(url_for("books.detail", book_id=book_id), code=303)


@reader_bp.post("/<int:book_id>/favorite")
@login_required
def favorite(book_id):
    return _update(book_id, ReaderService().favorite, "saved", "Favourites updated.")


@reader_bp.post("/<int:book_id>/rate")
@login_required
def rate(book_id):
    return _update(book_id, ReaderService().rate, "score", "Your rating was saved.")


@reader_bp.post("/<int:book_id>/status")
@login_required
def status(book_id):
    return _update(book_id, ReaderService().status, "status", "Reading status updated.")


@reader_bp.post("/preferences")
@login_required
def preferences():
    try:
        ReaderService().save_preferences(current_user.id, request.form.getlist("genre_ids"),
                                         request.form.getlist("author_ids"), request.form.get("mode"))
    except ValueError as exc:
        flash(str(exc), "error")
    else:
        flash("Reading preferences saved.", "success")
    return redirect(url_for("auth.profile"), code=303)
