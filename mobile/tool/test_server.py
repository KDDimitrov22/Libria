"""Ephemeral Flask fixture used exclusively by the opt-in Dart contract test."""
from pathlib import Path
import sys

from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app import create_app
from extensions import db
from models import Author, Book, Genre

app = create_app("testing", SQLALCHEMY_DATABASE_URI="sqlite:///:memory:", WTF_CSRF_ENABLED=True)
with app.app_context():
    db.create_all()
    author = Author(name="J. R. R. Tolkien")
    genre = Genre(name="Fantasy", slug="fantasy")
    db.session.add(Book(title="The Hobbit", isbn="0345272579", authors=[author], genres=[genre]))
    db.session.add(Book(title="The Two Towers", authors=[author], genres=[genre]))
    db.session.commit()

server = make_server("127.0.0.1", 0, app)
print(server.server_port, flush=True)
server.serve_forever()
