"""Read the searchable catalogue in batches."""
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from extensions import db
from models.book import Book
from models.book_recognition_history import BookRecognitionHistory as Scan


def scan_history(user_id, page):
    query = (select(Scan).where(Scan.user_id == user_id)
             .options(selectinload(Scan.matched_book))
             .order_by(Scan.created_at.desc(), Scan.id.desc()))
    return db.paginate(query, page=page, per_page=10, error_out=False)


def catalogue():
    query = select(Book).options(selectinload(Book.authors)).execution_options(yield_per=250)
    return db.session.scalars(query)
