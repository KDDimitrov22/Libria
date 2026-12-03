"""Identify and explicitly confirm catalogue editions."""
import logging
import re
from uuid import uuid4

from sqlalchemy import select
from extensions import db
from models.book_recognition_history import BookRecognitionHistory as Scan
from repositories.recognition_repository import catalogue
from ai.computer_vision import readers
from ai.computer_vision.matching import candidates

logger = logging.getLogger(__name__)


def recognize(data, user_id):
    from ai.computer_vision.cover import prepare
    color, enhanced = prepare(data)
    warnings = []
    lines, codes = [], set()
    for label, fn, image in (("Text recognition", readers.read_lines, enhanced),
                             ("Barcode recognition", readers.read_barcodes, color)):
        try:
            result = fn(image)
        except Exception:
            logger.exception("%s unavailable", label)
            warnings.append(f"{label} is unavailable.")
        else:
            if label == "Text recognition":
                lines = result
            else:
                codes = result
    if len(warnings) == 2:
        raise RuntimeError("The recognition readers are unavailable.")
    for line in lines:
        for token in re.findall(r"(?<!\d)(?:[0-9][ -]?){9,12}[0-9Xx](?!\d)", line):
            isbn = readers.isbn13(token)
            if isbn:
                codes.add(isbn)
    matches = candidates(catalogue(), lines, codes) if lines or codes else []
    scan = Scan(user_id=user_id, image_path=f"discarded/{uuid4().hex}",
                ocr_text="\n".join(lines), candidates=matches)
    db.session.add(scan)
    db.session.commit()
    return scan, warnings


def get_scan(scan_id, user_id, *, for_update=False):
    query = select(Scan).where(Scan.id == scan_id, Scan.user_id == user_id)
    scan = db.session.scalar(query.with_for_update() if for_update else query)
    if scan is None:
        raise LookupError
    return scan


def confirm(scan_id, book_id, user_id):
    scan = get_scan(scan_id, user_id, for_update=True)
    match = next((row for row in scan.candidates if row["id"] == book_id), None)
    if not match or (scan.is_confirmed and scan.matched_book_id != book_id):
        raise ValueError("Choose a candidate from this scan.")
    from models.book import Book
    if db.session.get(Book, book_id) is None:
        raise LookupError
    scan.matched_book_id = book_id
    scan.confidence = match["score"]
    scan.is_confirmed = True
    db.session.commit()
    return scan
