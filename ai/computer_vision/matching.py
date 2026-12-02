"""Compare imperfect OCR lines against edition metadata."""
from difflib import SequenceMatcher
from heapq import nlargest
import re

from ai.computer_vision.readers import isbn13


def normalize(value):
    return " ".join(re.findall(r"\w+", value.casefold()))


def similarity(field, lines):
    target = normalize(field or "")
    if not target:
        return 0.0
    return max((SequenceMatcher(None, target, line).ratio() for line in lines), default=0.0)


def candidates(books, lines, isbns):
    normalized = [normalize(line) for line in lines]
    phrases = normalized + [" ".join(pair) for pair in zip(normalized, normalized[1:])]

    def matches():
        for book in books:
            exact = isbn13(book.isbn or "") in isbns
            title = similarity(book.title, phrases)
            author = max((similarity(a.name, normalized) for a in book.authors), default=0)
            publisher = similarity(book.publisher, normalized)
            if not exact and title < 0.65 and author < 0.85:
                continue
            score = 1.0 if exact else 0.72*title + 0.24*author + 0.04*publisher
            evidence = [name for name, found in (("ISBN", exact), ("title", title >= 0.65),
                        ("author", author >= 0.85), ("publisher", publisher >= 0.85)) if found]
            yield dict(id=book.id, title=book.title, author=", ".join(a.name for a in book.authors),
                       publisher=book.publisher, isbn=book.isbn, score=score, evidence=evidence)

    return nlargest(5, matches(), key=lambda row: (row["score"], -row["id"]))
