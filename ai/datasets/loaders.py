"""Input loading for external recommendation datasets."""

from __future__ import annotations

from pathlib import Path
import re

import pandas as pd


_ALIASES: dict[str, set[str]] = {
    "isbn": {"isbn", "bookid", "bookidentifier"},
    "title": {"booktitle", "title"},
    "author": {"bookauthor", "author", "authors"},
    "publication_year": {"yearofpublication", "publicationyear", "year"},
    "publisher": {"publisher"},
    "genres": {"genre", "genres", "subjects", "categories"},
    "user_id": {"userid", "user"},
    "location": {"location"},
    "age": {"age"},
    "rating": {"bookrating", "rating", "score"},
}


class DatasetLoadError(ValueError):
    """Raised when an input dataset is missing or cannot be parsed."""


def _column_key(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def _canonicalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    aliases = {
        alias: canonical
        for canonical, names in _ALIASES.items()
        for alias in names
    }
    rename = {
        column: aliases[_column_key(column)]
        for column in frame.columns
        if _column_key(column) in aliases
    }
    return frame.rename(columns=rename)


def _find_csv(directory: Path, expected_stems: set[str]) -> Path:
    if not directory.is_dir():
        raise DatasetLoadError(f"Dataset directory does not exist: {directory}")

    matches = [
        path
        for path in directory.iterdir()
        if path.is_file()
        and path.suffix.casefold() == ".csv"
        and path.stem.casefold().replace("-", "").replace("_", "") in expected_stems
    ]
    if not matches:
        expected = ", ".join(sorted(expected_stems))
        raise DatasetLoadError(
            f"Missing CSV in {directory}; expected one of: {expected}"
        )
    if len(matches) > 1:
        raise DatasetLoadError(
            f"Ambiguous CSV files in {directory}: "
            + ", ".join(path.name for path in matches)
        )
    return matches[0]


def _read_book_crossing_csv(path: Path) -> pd.DataFrame:
    last_error: UnicodeDecodeError | pd.errors.ParserError | None = None
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            frame = pd.read_csv(
                path,
                sep=";",
                encoding=encoding,
                dtype="string",
                keep_default_na=False,
                low_memory=False,
            )
            if len(frame.columns) == 1:
                frame = pd.read_csv(
                    path,
                    sep=",",
                    encoding=encoding,
                    dtype="string",
                    keep_default_na=False,
                    low_memory=False,
                )
            return _canonicalize_columns(frame)
        except (UnicodeDecodeError, pd.errors.ParserError) as error:
            last_error = error
    raise DatasetLoadError(f"Could not parse {path}: {last_error}") from last_error


def load_book_crossing(directory: str | Path) -> dict[str, pd.DataFrame]:
    """Load Book-Crossing's Books, Users, and Ratings CSV files without editing them."""
    root = Path(directory)
    paths = {
        "books": _find_csv(root, {"books", "bxbooks"}),
        "users": _find_csv(root, {"users", "bxusers"}),
        "ratings": _find_csv(root, {"ratings", "bxratings", "bxbookratings"}),
    }
    return {name: _read_book_crossing_csv(path) for name, path in paths.items()}
