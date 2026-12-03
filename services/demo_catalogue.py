"""Load a small, reproducible catalogue from local Book-Crossing exports."""
import csv
from collections import Counter
from pathlib import Path

from sqlalchemy import select

from extensions import db
from models import Author, Book, Genre


# Editorial genre labels for these editions. Bibliographic fields come from the CSV.
EDITIONS = {
    "0345272579": "Fantasy", "0439064872": "Fantasy", "0440998050": "Science Fiction",
    "0345342968": "Science Fiction", "0449212602": "Science Fiction",
    "055321215X": "Classics", "0451518845": "Classics", "0684801523": "Classics",
    "0804106304": "Literary Fiction", "0452280621": "Literary Fiction",
    "0446310786": "Literary Fiction", "0812505018": "Children's Fiction",
}


def load_demo(directory: Path) -> int:
    with (directory / "books.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["book_id"] in EDITIONS]
    counts, totals = Counter(), Counter()
    with (directory / "interactions.csv").open(encoding="utf-8-sig", newline="") as stream:
        for event in csv.DictReader(stream):
            isbn = event["book_id"]
            if isbn in EDITIONS and float(event["rating"]) > 0:
                counts[isbn] += 1
                totals[isbn] += float(event["rating"]) / 2
    added = 0
    for row in rows:
        isbn = row["book_id"]
        if db.session.scalar(select(Book.id).where(Book.isbn == isbn)):
            continue
        name, category = row["author"], EDITIONS[isbn]
        author = db.session.scalar(select(Author).filter_by(name=name)) or Author(name=name)
        genre = db.session.scalar(select(Genre).filter_by(name=category)) or Genre(
            name=category, slug=category.lower().replace("'", "").replace(" ", "-"))
        db.session.add(Book(title=row["title"], isbn=isbn, publisher=row["publisher"],
                            publication_year=int(row["publication_year"]), authors=[author],
                            genres=[genre], rating_count=counts[isbn],
                            average_rating=totals[isbn] / counts[isbn] if counts[isbn] else 0))
        added += 1
    db.session.commit()
    return added
