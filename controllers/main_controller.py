"""Public foundation routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template


main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def index() -> str:
    """Render the temporary public landing page."""
    return render_template("layouts/home.html")


@main_bp.get("/health")
def health_check():
    """Expose a lightweight endpoint useful for local checks and deployment."""
    return jsonify(status="ok", service="libria")
