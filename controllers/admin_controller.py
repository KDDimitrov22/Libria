"""Administrator-only catalogue management."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
import click

from forms.admin_forms import AuthorForm, BookForm, GenreForm
from models import Role
from repositories import admin_repository as repo
from services import admin_service


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
FORMS = {"books": BookForm, "authors": AuthorForm, "genres": GenreForm}
LABELS = {"books": "book", "authors": "author", "genres": "genre"}


@admin_bp.cli.command("grant")
@click.argument("username")
def grant_admin(username):
    """Grant administration access to an existing account from the local CLI."""
    from sqlalchemy import select
    from extensions import db
    from models import User

    account = db.session.scalar(select(User).where(User.username == username))
    if account is None:
        raise click.ClickException("No account has that username.")
    account.role = Role.ADMIN
    db.session.commit()
    click.echo(f"Granted catalogue administration to {username}.")


@admin_bp.before_request
@login_required
def require_admin():
    if current_user.role != Role.ADMIN:
        abort(403)


@admin_bp.get("/")
def index():
    return render_template("admin/index.html", stats=repo.statistics())


@admin_bp.get("/<any(books,authors,genres):kind>")
def entries(kind):
    search = request.args.get("q", "").strip()[:150]
    number = request.args.get("page", 1, type=int)
    if not 1 <= number <= 10_000_000:
        abort(400)
    return render_template("admin/entries.html", kind=kind, label=LABELS[kind], q=search,
                           page=repo.page(kind, number, search))


@admin_bp.route("/<any(books,authors,genres):kind>/new", methods=["GET", "POST"])
@admin_bp.route("/<any(books,authors,genres):kind>/<int:identifier>/edit", methods=["GET", "POST"])
def edit(kind, identifier=None):
    record = repo.get_record(kind, identifier) if identifier is not None else repo.MODELS[kind]()
    if record is None:
        abort(404)
    form = FORMS[kind]()
    if kind == "books":
        form.authors.choices = repo.choices("authors")
        form.genres.choices = repo.choices("genres")
    elif kind == "genres":
        form.parent_id.choices = [(0, "None")] + [(i, n) for i, n in repo.choices("genres") if i != identifier]
    if request.method == "GET" and identifier is not None:
        for field in form:
            if field.name in {"authors", "genres"}:
                field.data = [obj.id for obj in getattr(record, field.name)]
            elif hasattr(record, field.name):
                field.data = getattr(record, field.name)
    if form.validate_on_submit():
        try:
            admin_service.save(kind, record, form.data)
        except ValueError as exc:
            flash(str(exc), "error")
        else:
            flash(f"{LABELS[kind].capitalize()} saved.", "success")
            return redirect(url_for("admin.entries", kind=kind))
    return render_template("admin/edit.html", kind=kind, label=LABELS[kind], form=form,
                           editing=identifier is not None), (400 if request.method == "POST" else 200)


@admin_bp.route("/<any(books,authors,genres):kind>/<int:identifier>/delete", methods=["GET", "POST"])
def remove(kind, identifier):
    record = repo.get_record(kind, identifier)
    if record is None:
        abort(404)
    if request.method == "POST":
        try:
            admin_service.delete(record)
        except ValueError as exc:
            flash(str(exc), "error")
        else:
            flash(f"{LABELS[kind].capitalize()} deleted.", "success")
        return redirect(url_for("admin.entries", kind=kind))
    return render_template("admin/delete.html", kind=kind, label=LABELS[kind],
                           name=record.title if kind == "books" else record.name)

