"""Authentication and authenticated-profile HTTP routes."""

from __future__ import annotations

from urllib.parse import urljoin, urlparse

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from forms.auth_forms import LoginForm, ProfileForm, RegistrationForm
from services.auth_service import AuthenticationError, AuthService, DuplicateAccountError
from services.reader_service import ReaderService
from services.discovery_service import recommendations_for_display


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register and sign in a new reader account."""
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))

    form = RegistrationForm()
    if form.validate_on_submit():
        try:
            user = AuthService().register(
                username=form.username.data,
                email=form.email.data,
                password=form.password.data,
            )
        except (DuplicateAccountError, ValueError) as exc:
            flash(str(exc), "error")
        else:
            login_user(user)
            flash("Welcome to Libria. Your account is ready.", "success")
            return redirect(_safe_next_url() or url_for("auth.dashboard"))
    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing reader."""
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        try:
            user = AuthService().authenticate(email=form.email.data, password=form.password.data)
        except (AuthenticationError, ValueError):
            flash("Invalid email address or password.", "error")
        else:
            login_user(user, remember=form.remember_me.data)
            flash("You are now signed in.", "success")
            return redirect(_safe_next_url() or url_for("auth.dashboard"))
    return render_template("auth/login.html", form=form)


@auth_bp.post("/logout")
@login_required
def logout():
    """End the current authenticated session."""
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("main.index"))


@auth_bp.get("/dashboard")
@login_required
def dashboard():
    """Show the initial protected reader dashboard."""
    reader = ReaderService()
    picks, error = recommendations_for_display(current_user.id, 5)
    return render_template("profile/dashboard.html", picks=picks, error=error,
                           recent=reader.recent(current_user.id), library=reader.library(current_user.id))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View and update the currently authenticated reader profile."""
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        try:
            AuthService().update_profile(
                current_user,
                first_name=form.first_name.data,
                last_name=form.last_name.data,
                bio=form.bio.data,
            )
        except ValueError as exc:
            flash(str(exc), "error")
        else:
            flash("Your profile has been updated.", "success")
            return redirect(url_for("auth.profile"))
    reader = ReaderService()
    genres, authors = reader.preference_choices()
    return render_template("profile/edit.html", form=form, genres=genres, authors=authors,
                           prefs=reader.preferences(current_user.id), library=reader.library(current_user.id))


def _safe_next_url() -> str | None:
    """Return a same-origin ``next`` target, rejecting open redirects."""
    target = request.args.get("next")
    if not target:
        return None
    reference = urlparse(request.host_url)
    candidate = urlparse(urljoin(request.host_url, target))
    if candidate.scheme != reference.scheme or candidate.netloc != reference.netloc:
        abort(400)
    # Redirect using the verified origin, including when a browser would
    # interpret the original relative reference differently from urljoin.
    return candidate.geturl()

