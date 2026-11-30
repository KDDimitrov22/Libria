"""Command-line entry point for importing and preparing Book-Crossing data."""

from __future__ import annotations

import argparse
from datetime import date
import hashlib
import os
from pathlib import Path

from ai.analysis.eda import create_eda_charts, summarize_dataset, write_json
from ai.datasets.loaders import load_book_crossing
from ai.preprocessing.cleaning import (
    clean_books,
    clean_ratings,
    clean_users,
    extract_book_genres,
)
from ai.preprocessing.splitting import split_interactions
from ai.preprocessing.validation import validate_frames


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_pipeline(
    input_dir: str | Path,
    processed_dir: str | Path,
    export_dir: str | Path,
    *,
    random_state: int = 42,
    validation_fraction: float = 0.1,
    test_fraction: float = 0.1,
    reference_year: int | None = None,
) -> dict[str, object]:
    """Load local source CSVs and write cleaned, split, and analytical outputs."""
    current_reference_year = (
        date.today().year if reference_year is None else reference_year
    )
    raw_frames = load_book_crossing(input_dir)
    validate_frames(raw_frames)

    books, books_stats = clean_books(raw_frames["books"], current_reference_year)
    users, users_stats = clean_users(raw_frames["users"])
    interactions, ratings_stats = clean_ratings(raw_frames["ratings"])

    known_books = set(books["book_id"])
    known_users = set(users["user_id"])
    before_orphan_filter = len(interactions)
    interactions = interactions.loc[
        interactions["book_id"].isin(known_books)
        & interactions["user_id"].isin(known_users)
    ].reset_index(drop=True)
    ratings_stats["orphan_interactions_removed"] = before_orphan_filter - len(interactions)
    ratings_stats["output_interactions"] = len(interactions)
    genres = extract_book_genres(books)

    splits = split_interactions(
        interactions,
        validation_fraction=validation_fraction,
        test_fraction=test_fraction,
        random_state=random_state,
    )
    split_stats = {name: int(len(frame)) for name, frame in splits.items()}
    cleaning_stats = {
        "books": books_stats,
        "users": users_stats,
        "ratings": ratings_stats,
    }
    statistics = summarize_dataset(
        books,
        users,
        interactions,
        genres,
        cleaning_stats,
        split_stats,
        reference_year=current_reference_year,
        random_state=random_state,
    )
    input_files = [
        path
        for path in Path(input_dir).iterdir()
        if path.is_file() and path.suffix.casefold() == ".csv"
    ]
    statistics["source_files"] = [
        {
            "name": path.name,
            "sha256": _file_sha256(path),
            "bytes": path.stat().st_size,
        }
        for path in sorted(
            input_files, key=lambda item: item.name.casefold()
        )
    ]

    processed = Path(processed_dir)
    exports = Path(export_dir)
    processed.mkdir(parents=True, exist_ok=True)
    exports.mkdir(parents=True, exist_ok=True)
    books.to_csv(processed / "books.csv", index=False)
    users.to_csv(processed / "users.csv", index=False)
    interactions.to_csv(processed / "interactions.csv", index=False)
    genres.to_csv(processed / "book_genres.csv", index=False)
    write_json(statistics, processed / "statistics.json")

    for name, frame in splits.items():
        frame.to_csv(exports / f"{name}.csv", index=False)
    write_json(
        {
            "evaluation_split": "seeded per-user random holdout; source has no timestamps",
            "random_state": random_state,
            "splits": {
                name: f"{name}.csv" for name in ("train", "validation", "test")
            },
            "collaborative_filtering": {
                "data": "the split interaction files",
                "columns": ["user_id", "book_id", "rating", "is_implicit"],
            },
            "content_based": {
                "data": "processed/books.csv and processed/book_genres.csv",
                "features": [
                    "title",
                    "author",
                    "publication_year",
                    "publisher",
                    "genre",
                ],
            },
            "hybrid": {
                "data": "join split interaction files to processed book metadata by book_id",
                "cold_start_note": "Book-Crossing does not provide genres; use metadata only where available.",
            },
            "processed_data": os.path.relpath(
                processed.resolve(), exports.resolve()
            ),
        },
        exports / "recommendation_inputs.json",
    )
    create_eda_charts(books, interactions, genres, exports / "eda")
    write_json(statistics, exports / "statistics.json")
    return statistics


def _parse_args() -> argparse.Namespace:
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Clean and analyze a locally obtained Book-Crossing dataset."
    )
    parser.add_argument("--input-dir", type=Path, default=base / "raw")
    parser.add_argument("--processed-dir", type=Path, default=base / "processed")
    parser.add_argument("--export-dir", type=Path, default=base / "exports")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--validation-fraction", type=float, default=0.1)
    parser.add_argument("--test-fraction", type=float, default=0.1)
    parser.add_argument("--reference-year", type=int, default=date.today().year)
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    statistics = run_pipeline(
        args.input_dir,
        args.processed_dir,
        args.export_dir,
        random_state=args.seed,
        validation_fraction=args.validation_fraction,
        test_fraction=args.test_fraction,
        reference_year=args.reference_year,
    )
    print(
        "Pipeline complete: "
        f"{statistics['counts']['books']} books, "
        f"{statistics['counts']['users']} users, "
        f"{statistics['counts']['interactions']} interactions."
    )


if __name__ == "__main__":
    main()
