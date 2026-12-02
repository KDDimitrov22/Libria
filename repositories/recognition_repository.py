"""Read the searchable catalogue in batches."""
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from extensions import db
from models.book import Book


def catalogue():
    query = select(Book).options(selectinload(Book.authors)).execution_options(yield_per=250)
    return db.session.scalars(query)
