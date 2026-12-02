"""Small, dependency-light helpers shared by recommendation algorithms."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Hashable

import numpy as np
import pandas as pd


BookId = Hashable


def require_columns(frame: pd.DataFrame, columns: Iterable[str], name: str) -> None:
    """Raise a useful error when a model input has no stable identifier."""
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"{name} is missing required columns: {', '.join(sorted(missing))}.")


def text(value: object) -> str:
    """Turn optional metadata into a compact tokenizable string."""
    if value is None or pd.isna(value):
        return ""
    return " ".join(str(value).split())


def split_labels(value: object) -> set[str]:
    """Return normalized labels from the pipe-separated dataset genre format."""
    return {label.strip().casefold() for label in text(value).replace(";", "|").split("|") if label.strip()}


def normalize_scores(
    scores: Mapping[BookId, float], candidates: Iterable[BookId]
) -> dict[BookId, float]:
    """Min-max normalize scores over *this* recommendation candidate set.

    Missing model scores deliberately become zero.  A positive constant model
    score means that all candidates are tied but supported, so each receives
    one; an all-zero/unknown model stays at zero.
    """
    candidate_list = list(dict.fromkeys(candidates))
    values = np.array([float(scores.get(book_id, 0.0)) for book_id in candidate_list])
    if not len(values) or np.allclose(values, 0.0):
        return dict.fromkeys(candidate_list, 0.0)
    low, high = float(values.min()), float(values.max())
    if np.isclose(low, high):
        return dict.fromkeys(candidate_list, 1.0)
    return {
        book_id: float((value - low) / (high - low))
        for book_id, value in zip(candidate_list, values, strict=True)
    }


def ordered_ids(scores: Mapping[BookId, float], excluded: Iterable[BookId], limit: int) -> list[BookId]:
    """Sort deterministically, eliminate seen books, and cap a recommendation list."""
    if limit < 1:
        raise ValueError("limit must be at least one.")
    excluded_set = set(excluded)
    return [
        book_id
        for book_id, _ in sorted(
            ((book_id, float(score)) for book_id, score in scores.items() if book_id not in excluded_set),
            key=lambda item: (-item[1], str(item[0])),
        )[:limit]
    ]
