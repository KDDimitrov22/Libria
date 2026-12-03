"""Public foundation routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template
from pathlib import Path
import click
from services.book_service import BookService


main_bp = Blueprint("main", __name__)


@main_bp.cli.command("demo-catalogue")
def demo_catalogue():
    """Load selected editions from the processed Book-Crossing dataset."""
    from services.demo_catalogue import load_demo

    directory = Path(__file__).resolve().parents[1] / "ai/datasets/processed"
    try:
        added = load_demo(directory)
    except FileNotFoundError as exc:
        raise click.ClickException("Run the Book-Crossing preprocessing pipeline first.") from exc
    click.echo(f"Added {added} editions.")


@main_bp.get("/")
def index() -> str:
    featured = BookService().browse(sort="popularity", per_page=4).books
    return render_template("layouts/home.html", featured=featured)


@main_bp.get("/health")
def health_check():
    """Expose a lightweight endpoint useful for local checks and deployment."""
    return jsonify(status="ok", service="libria")
