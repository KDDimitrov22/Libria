"""Evaluate real OCR on reproducible variations of a supplied cover photo."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from ai.computer_vision.cover import prepare
from ai.computer_vision.matching import candidates
from ai.computer_vision.readers import read_barcodes, read_scored_lines
from app import create_app
from extensions import db
from models import Author, Book


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    original = args.image.read_bytes()
    image = cv2.imdecode(np.frombuffer(original, dtype=np.uint8), cv2.IMREAD_COLOR)
    height, width = image.shape[:2]
    source = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
    target = np.float32([[width * .10, height * .04], [width * .96, 0],
                         [width * .90, height * .96], [width * .03, height - 1]])
    variants = [
        ("original", image),
        ("blur_9x9", cv2.GaussianBlur(image, (9, 9), 2)),
        ("dark_50_percent", cv2.convertScaleAbs(image, alpha=.5)),
        ("perspective", cv2.warpPerspective(image, cv2.getPerspectiveTransform(source, target),
                                            (width, height), borderValue=(255, 255, 255))),
        ("upper_half", image[:height // 2, :]),
    ]
    app = create_app("testing", SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
                     SQLALCHEMY_ENGINE_OPTIONS={})
    result = {"source_sha256": hashlib.sha256(original).hexdigest(),
              "description": "One real cover, digitally transformed; match scores are not probabilities.",
              "cases": []}
    with app.app_context():
        db.create_all()
        author = Author(name="J. R. R. Tolkien")
        db.session.add_all([Book(title="The Hobbit", isbn="0345272579", authors=[author]),
                            Book(title="The Hobbit", isbn="1594130051", authors=[author]),
                            Book(title="Harry Potter and the Chamber of Secrets (Book 2)", isbn="0439064872")])
        db.session.commit()
        catalogue = db.session.query(Book).all()
        for label, variant in variants:
            ok, encoded = cv2.imencode(".png", variant)
            if not ok:
                raise RuntimeError("Could not encode the image variant.")
            color, enhanced = prepare(encoded.tobytes())
            lines = read_scored_lines(enhanced)
            barcodes = read_barcodes(color)
            matches = candidates(catalogue, [line for line, _ in lines], barcodes)
            unknown = candidates([catalogue[2]], [line for line, _ in lines], barcodes)
            result["cases"].append({"condition": label, "ocr_lines": lines,
                                    "barcodes": sorted(barcodes), "candidates": matches,
                                    "matches_without_hobbit_in_catalogue": unknown})
            args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(f"Completed {label}", flush=True)


if __name__ == "__main__":
    main()
