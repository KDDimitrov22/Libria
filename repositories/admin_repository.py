"""Catalogue administration queries and transactions."""
from sqlalchemy import func, select

from extensions import db
from models import Author, Book, Genre, Rating, User


MODELS = {"books": Book, "authors": Author, "genres": Genre}


def get_record(kind, identifier):
    return db.session.get(MODELS[kind], identifier)


def page(kind, number, search):
    model = MODELS[kind]
    label = model.title if kind == "books" else model.name
    query = select(model)
    if search:
        query = query.where(label.icontains(search, autoescape=True))
    return db.paginate(query.order_by(label, model.id), page=number, per_page=20, error_out=False)


def choices(kind):
    model = MODELS[kind]
    return [(identifier, name) for identifier, name in
            db.session.execute(select(model.id, model.name).order_by(model.name))]


def selected(kind, identifiers):
    model = MODELS[kind]
    return list(db.session.scalars(select(model).where(model.id.in_(identifiers))))


def statistics():
    return {name: db.session.scalar(select(func.count()).select_from(model)) for name, model in
            [("Books", Book), ("Authors", Author), ("Genres", Genre), ("Readers", User), ("Ratings", Rating)]}


def persist(record, *, delete=False):
    if delete:
        db.session.delete(record)
    else:
        db.session.add(record)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
