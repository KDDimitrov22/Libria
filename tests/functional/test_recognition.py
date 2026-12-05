"""Exercise upload and confirmation with a rendered sample book cover."""
from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from ai.computer_vision import readers
from ai.computer_vision.cover import prepare
from extensions import db
from models import Book, BookRecognitionHistory, Favorite, Rating, ReadingHistory


def cover(size=(400, 600)):
    picture = Image.new("RGB", size, "white")
    ImageDraw.Draw(picture).text((20, 40), "Forest Atlas", fill="black")
    data = BytesIO()
    picture.save(data, format="PNG")
    return data.getvalue()


def test_image_validation():
    color, enhanced = prepare(cover())
    assert color.shape == enhanced.shape == (600, 400, 3)
    for invalid in [b"invalid", cover((20, 20)), b"x" * (8*1024*1024+1)]:
        with pytest.raises(ValueError):
            prepare(invalid)


def test_checksums():
    assert readers.isbn13("0-306-40615-2") == readers.isbn13("9780306406157") == "9780306406157"
    assert readers.isbn13("9780306406158") is None
    assert readers.isbn13("4006381333931") is None


def test_real_ean13_cover():
    # EAN-13 modules for the printed ISBN 9780306406157.
    left = ["0001101", "0011001", "0010011", "0111101", "0100011",
            "0110001", "0101111", "0111011", "0110111", "0001011"]
    right = [s.translate(str.maketrans("01", "10")) for s in left]
    isbn = "9780306406157"
    bars = "101"
    for digit, parity in zip(isbn[1:7], "LGGLGL"):
        bars += left[int(digit)] if parity == "L" else right[int(digit)][::-1]
    bars += "01010" + "".join(right[int(digit)] for digit in isbn[7:]) + "101"
    image = Image.new("RGB", (440, 340), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 30), "Sample back cover", fill="black")
    for i, bit in enumerate(bars):
        if bit == "1":
            draw.rectangle((50+3*i, 150, 52+3*i, 240), fill="black")
    data = BytesIO()
    image.save(data, format="JPEG")
    color, _ = prepare(data.getvalue())
    assert readers.read_barcodes(color) == {isbn}


def test_scan_and_confirm(client, app, monkeypatch):
    assert client.get("/recognition").status_code == 302
    client.post("/auth/register", data=dict(username="scanreader", email="scan@example.com",
                password="a-long-reader-password", confirm_password="a-long-reader-password"))
    db.session.add_all([Book(title="Forest Atlas"), Book(title="Forest Atlas")])
    db.session.commit()
    monkeypatch.setattr(readers, "read_lines", lambda image: ["Forest AtIas"])
    response = client.post("/recognition", data={"cover": (BytesIO(cover()), "../cover.png")})
    assert response.status_code == 200 and response.data.count(b"Confirm this edition") == 2
    scan = db.session.query(BookRecognitionHistory).one()
    assert not scan.is_confirmed and scan.matched_book_id is None
    assert b"Review possible match: Forest Atlas" in client.get("/recognition").data
    assert b"Confirm this edition" in client.get(f"/recognition?scan={scan.id}").data
    url = f"/recognition/{scan.id}/confirm"
    assert client.post(url, data={"book_id": 9999}).status_code == 400
    assert client.post(url, data={"book_id": scan.candidates[0]["id"]}).status_code == 302
    assert scan.is_confirmed
    assert b"Confirmed" in client.get("/recognition").data
    assert all(db.session.query(model).count() == 0 for model in (Rating, Favorite, ReadingHistory))
    client.post("/auth/logout")
    client.post("/auth/register", data=dict(username="anotherreader", email="another@example.com",
                password="a-long-reader-password", confirm_password="a-long-reader-password"))
    assert client.post(url, data={"book_id": 1}).status_code == 404
    own_history = client.get("/recognition").data.split(b'id="scan-history"', 1)[1]
    assert b"Forest Atlas" not in own_history
    assert client.get(f"/recognition?scan={scan.id}").status_code == 404
