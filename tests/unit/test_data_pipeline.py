from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from ai.datasets.loaders import DatasetLoadError, load_book_crossing
from ai.datasets.pipeline import run_pipeline
from ai.preprocessing.cleaning import clean_books, clean_ratings, clean_users
from ai.preprocessing.splitting import split_interactions


def test_cleaning_preserves_ids_and_normalizes_metadata() -> None:
    books, book_stats = clean_books(
        pd.DataFrame(
            {
                "isbn": [" 0-123 ", "0123", ""],
                "title": ["  The   Book ", "the book", "No identifier"],
                "author": ["A. Author", "", "Unknown"],
                "publication_year": ["2001", "2001", "not a year"],
                "publisher": ["Pub", "", "Pub"],
                "genres": ["Fantasy| Fiction", "fiction", ""],
            }
        ),
        reference_year=2026,
    )
    users, user_stats = clean_users(
        pd.DataFrame(
            {
                "user_id": [" 001 ", "001", "002"],
                "location": [" New   York ", "new york", ""],
                "age": ["35", "not known", "150"],
            }
        )
    )
    ratings, rating_stats = clean_ratings(
        pd.DataFrame(
            {
                "user_id": ["001", "001", "001", "001", "002"],
                "isbn": ["0-123", "0123", "0123", "0123", "0123"],
                "rating": ["8", "6", "0", "11", "invalid"],
            }
        )
    )

    assert len(books) == 1
    assert books.loc[0, "source_book_id"] == " 0-123 "
    assert books.loc[0, "book_id"] == "0123"
    assert books.loc[0, "title"] == "The Book"
    assert books.loc[0, "genres"] == "Fantasy|Fiction"
    assert book_stats["duplicate_identifiers_merged"] == 1
    assert len(users) == 2
    assert users.loc[0, "source_user_id"] == " 001 "
    assert users.loc[0, "location"] == "new york"
    assert pd.isna(users.loc[1, "age"])
    assert user_stats["invalid_ages"] == 2
    assert len(ratings) == 1
    assert ratings.loc[0, "rating"] == pytest.approx(7.0)
    assert not ratings.loc[0, "is_implicit"]
    assert rating_stats["invalid_ratings"] == 2


def test_implicit_only_duplicate_rating_stays_implicit() -> None:
    ratings, stats = clean_ratings(
        pd.DataFrame(
            {
                "user_id": ["u1", "u1"],
                "isbn": ["b1", "b1"],
                "rating": ["0", "0"],
            }
        )
    )

    assert len(ratings) == 1
    assert ratings.loc[0, "rating"] == 0
    assert ratings.loc[0, "is_implicit"]
    assert stats["duplicate_pairs_merged"] == 1


def test_split_is_deterministic_disjoint_and_keeps_sparse_users_in_train() -> None:
    interactions = pd.DataFrame(
        [
            {"user_id": "u1", "book_id": f"b{i}", "rating": i, "is_implicit": False}
            for i in range(10)
        ]
        + [{"user_id": "u2", "book_id": "only", "rating": 0, "is_implicit": True}]
    )

    first = split_interactions(interactions, random_state=17)
    second = split_interactions(interactions, random_state=17)

    for name in first:
        pd.testing.assert_frame_equal(first[name], second[name])
    assert len(first["train"]) + len(first["validation"]) + len(first["test"]) == len(
        interactions
    )
    assert len(first["validation"]) > 0
    assert len(first["test"]) > 0
    assert "u2" in set(first["train"]["user_id"])
    keys = [
        set(zip(frame["user_id"], frame["book_id"]))
        for frame in first.values()
    ]
    assert not (keys[0] & keys[1] or keys[0] & keys[2] or keys[1] & keys[2])


def _write_source_dataset(directory: Path) -> None:
    pd.DataFrame(
        {
            "ISBN": ["0001", "0002"],
            "Book-Title": ["Book One", "Book Two"],
            "Book-Author": ["Author One", "Author Two"],
            "Year-Of-Publication": ["2001", "2002"],
            "Publisher": ["Press", "Press"],
        }
    ).to_csv(directory / "Books.csv", sep=";", index=False, encoding="latin-1")
    pd.DataFrame(
        {"User-ID": ["01", "02"], "Location": ["A", "B"], "Age": ["30", "40"]}
    ).to_csv(directory / "Users.csv", sep=";", index=False, encoding="latin-1")
    pd.DataFrame(
        {
            "User-ID": ["01", "01", "01", "02"],
            "ISBN": ["0001", "0002", "0001", "0002"],
            "Book-Rating": ["8", "0", "6", "9"],
        }
    ).to_csv(directory / "Ratings.csv", sep=";", index=False, encoding="latin-1")


def test_pipeline_exports_clean_data_stats_charts_and_preserves_raw(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    _write_source_dataset(raw_dir)
    raw_bytes = {path.name: path.read_bytes() for path in raw_dir.iterdir()}

    stats = run_pipeline(
        raw_dir,
        tmp_path / "processed",
        tmp_path / "exports",
        random_state=3,
        reference_year=2026,
    )

    assert stats["counts"]["books"] == 2
    assert stats["counts"]["users"] == 2
    assert stats["counts"]["interactions"] == 3
    assert stats["source_files"][0]["sha256"]
    assert len(stats["source_files"]) == 3
    assert (tmp_path / "processed" / "books.csv").is_file()
    assert (tmp_path / "processed" / "interactions.csv").is_file()
    assert (tmp_path / "processed" / "statistics.json").is_file()
    assert (tmp_path / "exports" / "recommendation_inputs.json").is_file()
    assert (tmp_path / "exports" / "train.csv").is_file()
    assert (tmp_path / "exports" / "validation.csv").is_file()
    assert (tmp_path / "exports" / "test.csv").is_file()
    assert len(list((tmp_path / "exports" / "eda").glob("*.png"))) == 4
    assert raw_bytes == {path.name: path.read_bytes() for path in raw_dir.iterdir()}
    manifest = json.loads(
        (tmp_path / "exports" / "recommendation_inputs.json").read_text(
            encoding="utf-8"
        )
    )
    assert manifest["collaborative_filtering"]["columns"][0] == "user_id"
    assert manifest["content_based"]["features"]


def test_loader_reports_missing_source_files(tmp_path: Path) -> None:
    with pytest.raises(DatasetLoadError, match="Missing CSV"):
        load_book_crossing(tmp_path)
