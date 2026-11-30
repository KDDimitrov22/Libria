"""Cleaning and normalization for Book-Crossing-shaped tabular data."""

from __future__ import annotations

import re
import unicodedata

import pandas as pd


_MISSING_TEXT = {"", "nan", "none", "null", "n/a", "na"}
_GENRE_SEPARATOR = re.compile(r"[|;]")


def _text(value: object) -> str:
    if pd.isna(value):
        return ""
    result = unicodedata.normalize("NFKC", str(value))
    result = " ".join(result.split())
    return "" if result.casefold() in _MISSING_TEXT else result


def _source_value(value: object) -> str:
    if pd.isna(value):
        return ""
    return str(value)


def _identifier(value: object) -> str:
    return _text(value)


def _book_identifier(value: object) -> str:
    return re.sub(r"[\s-]+", "", _identifier(value)).upper()


def _first_nonempty(values: pd.Series) -> str:
    for value in values:
        if value:
            return str(value)
    return ""


def _union_genres(values: pd.Series) -> str:
    genres: dict[str, str] = {}
    for value in values:
        for item in _GENRE_SEPARATOR.split(value):
            name = _text(item)
            if name:
                genres.setdefault(name.casefold(), name)
    return "|".join(genres.values())


def clean_books(
    source: pd.DataFrame, reference_year: int
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Normalize metadata and merge duplicate ISBN rows, retaining source fields."""
    frame = source.copy()
    for column in ("isbn", "title", "author", "publication_year", "publisher", "genres"):
        if column not in frame.columns:
            frame[column] = ""

    frame["source_book_id"] = frame["isbn"].map(_source_value)
    frame["book_id"] = frame["isbn"].map(_book_identifier)
    frame["title_original"] = frame["title"].map(_source_value)
    frame["author_original"] = frame["author"].map(_source_value)
    frame["publisher_original"] = frame["publisher"].map(_source_value)
    frame["title"] = frame["title_original"].map(_text)
    frame["author"] = frame["author_original"].map(_text)
    frame["publisher"] = frame["publisher_original"].map(_text)
    frame["title_key"] = frame["title"].str.casefold()
    frame["author_key"] = frame["author"].str.casefold()
    frame["genres"] = frame["genres"].map(_text)

    year_text = frame["publication_year"].map(_text)
    years = pd.to_numeric(year_text, errors="coerce")
    valid_year = (
        years.between(1000, reference_year + 1) & years.mod(1).eq(0)
    )
    missing_years = int((year_text == "").sum() + years.eq(0).sum())
    invalid_years = int(
        (year_text.ne("") & (years.isna() | (years.ne(0) & ~valid_year))).sum()
    )
    frame["publication_year"] = years.where(valid_year).astype("Int64")
    missing_identifiers = int((frame["book_id"] == "").sum())
    frame = frame.loc[frame["book_id"] != ""].copy()
    before_deduplication = len(frame)

    aggregations = {
        column: _first_nonempty
        for column in (
            "source_book_id",
            "title",
            "title_original",
            "author",
            "author_original",
            "publisher",
            "publisher_original",
            "title_key",
            "author_key",
        )
    }
    aggregations["publication_year"] = "first"
    aggregations["genres"] = _union_genres
    cleaned = (
        frame.groupby("book_id", sort=False, as_index=False)
        .agg(aggregations)
        .reset_index(drop=True)
    )
    stats = {
        "input_rows": len(source),
        "missing_identifiers": missing_identifiers,
        "duplicate_identifiers_merged": before_deduplication - len(cleaned),
        "invalid_publication_years": invalid_years,
        "missing_publication_years": missing_years,
        "output_books": len(cleaned),
    }
    return cleaned, stats


def clean_users(source: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Normalize users, preserving source IDs and nulling implausible ages."""
    frame = source.copy()
    for column in ("user_id", "location", "age"):
        if column not in frame.columns:
            frame[column] = ""

    frame["source_user_id"] = frame["user_id"].map(_source_value)
    frame["user_id"] = frame["user_id"].map(_identifier)
    frame["location_original"] = frame["location"].map(_source_value)
    frame["location"] = frame["location_original"].map(_text).str.casefold()
    age_text = frame["age"].map(_text)
    ages = pd.to_numeric(age_text, errors="coerce")
    valid_age = ages.between(5, 120) & ages.mod(1).eq(0)
    invalid_ages = int((age_text.ne("") & (ages.isna() | ~valid_age)).sum())
    missing_ages = int((age_text == "").sum())
    frame["age"] = ages.where(valid_age).astype("Int64")
    missing_identifiers = int((frame["user_id"] == "").sum())
    frame = frame.loc[frame["user_id"] != ""].copy()
    before_deduplication = len(frame)

    cleaned = (
        frame.groupby("user_id", sort=False, as_index=False)
        .agg(
            source_user_id=("source_user_id", _first_nonempty),
            location=("location", _first_nonempty),
            location_original=("location_original", _first_nonempty),
            age=("age", "first"),
        )
        .reset_index(drop=True)
    )
    stats = {
        "input_rows": len(source),
        "missing_identifiers": missing_identifiers,
        "duplicate_identifiers_merged": before_deduplication - len(cleaned),
        "invalid_ages": invalid_ages,
        "missing_ages": missing_ages,
        "output_users": len(cleaned),
    }
    return cleaned, stats


def clean_ratings(
    source: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Keep 0 as implicit feedback; drop invalid values and aggregate duplicate pairs."""
    frame = source.copy()
    for column in ("user_id", "isbn", "rating"):
        if column not in frame.columns:
            frame[column] = ""

    frame["source_user_id"] = frame["user_id"].map(_source_value)
    frame["user_id"] = frame["user_id"].map(_identifier)
    frame["source_book_id"] = frame["isbn"].map(_source_value)
    frame["book_id"] = frame["isbn"].map(_book_identifier)
    frame["rating"] = pd.to_numeric(frame["rating"].map(_text), errors="coerce")
    missing_ids = (frame["user_id"] == "") | (frame["book_id"] == "")
    valid_rating = frame["rating"].eq(0) | (
        frame["rating"].between(1, 10) & frame["rating"].mod(1).eq(0)
    )
    invalid_ratings = int((~missing_ids & ~valid_rating).sum())
    invalid_rating_values = int((~missing_ids & frame["rating"].isna()).sum())
    frame = frame.loc[~missing_ids & valid_rating].copy()

    if frame.empty:
        result = pd.DataFrame(
            columns=[
                "user_id",
                "book_id",
                "source_user_id",
                "source_book_id",
                "rating",
                "is_implicit",
            ]
        )
        return result, {
            "input_rows": len(source),
            "missing_identifiers": int(missing_ids.sum()),
            "invalid_ratings": invalid_ratings,
            "unparseable_ratings": invalid_rating_values,
            "duplicate_pairs_merged": 0,
            "output_interactions": 0,
        }

    pair_keys = ["user_id", "book_id"]
    source_ids = (
        frame.groupby(pair_keys, sort=False, as_index=False)
        .agg(
            source_user_id=("source_user_id", "first"),
            source_book_id=("source_book_id", "first"),
        )
    )
    explicit = (
        frame.loc[frame["rating"] > 0]
        .groupby(pair_keys, sort=False, as_index=False)["rating"]
        .mean()
    )
    implicit = (
        frame.loc[frame["rating"] == 0, pair_keys]
        .drop_duplicates()
        .assign(rating=0.0)
    )
    combined = pd.concat([explicit, implicit], ignore_index=True)
    combined = combined.drop_duplicates(pair_keys, keep="first")
    cleaned = (
        source_ids.merge(combined, on=pair_keys, how="inner", validate="one_to_one")
        .sort_values(pair_keys, kind="stable")
        .reset_index(drop=True)
    )
    cleaned["is_implicit"] = cleaned["rating"].eq(0)
    stats = {
        "input_rows": len(source),
        "missing_identifiers": int(missing_ids.sum()),
        "invalid_ratings": invalid_ratings,
        "unparseable_ratings": invalid_rating_values,
        "duplicate_pairs_merged": len(frame) - len(cleaned),
        "output_interactions": len(cleaned),
    }
    return cleaned, stats


def extract_book_genres(books: pd.DataFrame) -> pd.DataFrame:
    """Return unique book/genre pairs for datasets that provide genre metadata."""
    pairs: list[tuple[str, str, str]] = []
    for row in books[["book_id", "genres"]].itertuples(index=False, name=None):
        book_id, raw_genres = row
        seen: set[str] = set()
        for item in _GENRE_SEPARATOR.split(str(raw_genres)):
            genre = _text(item)
            key = genre.casefold()
            if genre and key not in seen:
                pairs.append((book_id, genre, key))
                seen.add(key)
    return pd.DataFrame(pairs, columns=["book_id", "genre", "genre_key"])
