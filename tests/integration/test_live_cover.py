"""Opt-in real inference through the Flask workflow, using a local front cover."""
import hashlib
import json
import os
from io import BytesIO
from pathlib import Path

import pytest

from extensions import db
from models import Author, Book, BookRecognitionHistory


def test_hobbit_cpu_upload(client, app):
    path = os.environ.get("LIBRIA_HOBBIT_COVER")
    if not path:
        pytest.skip("Set LIBRIA_HOBBIT_COVER to the real front-cover image.")
    from ai.computer_vision.cover import prepare
    from ai.computer_vision.readers import read_barcodes, read_scored_lines

    data = Path(path).read_bytes()
    color, enhanced = prepare(data)
    assert not read_barcodes(color)
    # Independent diagnostic pass on the same pixels as the Flask request.
    lines = read_scored_lines(enhanced)
    author = Author(name="J. R. R. Tolkien")
    target = Book(title="The Hobbit", isbn="0345272579", authors=[author])
    db.session.add_all([target, Book(title="The Hobbit", isbn="1594130051", authors=[author]),
                        Book(title="Harry Potter and the Chamber of Secrets (Book 2)", isbn="0439064872")])
    db.session.commit()
    client.post("/auth/register", data=dict(username="livereader", email="live@example.com",
                password="a-long-reader-password", confirm_password="a-long-reader-password"))
    response = client.post("/recognition", data={"cover": (BytesIO(data), Path(path).name)})
    assert response.status_code == 200
    scan = db.session.query(BookRecognitionHistory).one()
    print(json.dumps(dict(sha256=hashlib.sha256(data).hexdigest(), diagnostic_lines=lines,
                          upload_text=scan.ocr_text, candidates=scan.candidates)))
    assert scan.ocr_text == "\n".join(text for text, _ in lines)
    assert "hobbit" in scan.ocr_text.casefold() and "tolkien" in scan.ocr_text.casefold()
    assert any(row["id"] == target.id and "title" in row["evidence"]
               and "ISBN" not in row["evidence"] for row in scan.candidates)
    assert not scan.is_confirmed
    result = client.post(f"/recognition/{scan.id}/confirm", data={"book_id": target.id})
    assert result.status_code == 302
    db.session.refresh(scan)
    assert scan.is_confirmed and scan.matched_book_id == target.id
    print(json.dumps(dict(confirmed_isbn=target.isbn, match_score=scan.confidence)))
