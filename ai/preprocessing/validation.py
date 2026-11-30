"""Structural validation for supported recommendation dataset inputs."""

from __future__ import annotations

import pandas as pd

from ai.datasets.loaders import DatasetLoadError


_REQUIRED_COLUMNS = {
    "books": {"isbn", "title"},
    "users": {"user_id"},
    "ratings": {"user_id", "isbn", "rating"},
}


def validate_frames(frames: dict[str, pd.DataFrame]) -> None:
    """Raise a readable error when a required table or identifier is absent."""
    missing_tables = _REQUIRED_COLUMNS.keys() - frames.keys()
    if missing_tables:
        raise DatasetLoadError(
            "Missing required tables: " + ", ".join(sorted(missing_tables))
        )

    errors = []
    for table, required in _REQUIRED_COLUMNS.items():
        missing_columns = required - set(frames[table].columns)
        if missing_columns:
            errors.append(
                f"{table}: missing columns {', '.join(sorted(missing_columns))}"
            )
    if errors:
        raise DatasetLoadError("Invalid dataset schema: " + "; ".join(errors))
