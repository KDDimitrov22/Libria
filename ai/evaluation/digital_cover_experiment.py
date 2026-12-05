"""Replay OCR on the four Standard Ebooks covers used in the Phase 8 evaluation."""

import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from ai.computer_vision.cover import prepare
from ai.computer_vision.matching import candidates
from ai.computer_vision.readers import read_barcodes, read_scored_lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Local JPEGs named after their title slug.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    titles = [
        ("Jane Austen", "Pride and Prejudice"),
        ("Mary Shelley", "Frankenstein"),
        ("Bram Stoker", "Dracula"),
        ("Charlotte Brontë", "Jane Eyre"),
    ]
    catalogue = [
        SimpleNamespace(id=i, title=title, authors=[SimpleNamespace(name=author)],
                        publisher=None, isbn=None)
        for i, (author, title) in enumerate(titles[:3], 1)
    ]
    report = []
    for author, title in titles:
        slug = title.lower().replace(" ", "-")
        author_slug = author.lower().replace(" ", "-").replace("ë", "e")
        data = (args.directory / f"{slug}.jpg").read_bytes()
        color, enhanced = prepare(data)
        lines = read_scored_lines(enhanced)
        codes = read_barcodes(color)
        report.append({
            "source": f"https://standardebooks.org/ebooks/{author_slug}/{slug}/downloads/cover.jpg",
            "sha256": hashlib.sha256(data).hexdigest(),
            "expected_title": title if title != "Jane Eyre" else None,
            "ocr_lines": lines,
            "barcodes": sorted(codes),
            "candidates": candidates(catalogue, [text for text, _ in lines], codes),
        })
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
