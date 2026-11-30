"""Deterministic interaction-level train/validation/test splitting."""

from __future__ import annotations

import numpy as np
import pandas as pd


def split_interactions(
    interactions: pd.DataFrame,
    *,
    validation_fraction: float = 0.1,
    test_fraction: float = 0.1,
    random_state: int = 42,
) -> dict[str, pd.DataFrame]:
    """Split unique user/item pairs per user without sending cold users to holdouts.

    Book-Crossing has no interaction timestamps, so this is a seeded random
    holdout rather than a claimed chronological evaluation split. Users with
    fewer than three interactions remain in train to retain training context.
    """
    if not 0 <= validation_fraction < 1:
        raise ValueError("validation_fraction must be between 0 and 1.")
    if not 0 <= test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1.")
    if validation_fraction + test_fraction >= 1:
        raise ValueError("validation_fraction + test_fraction must be below 1.")
    if random_state < 0:
        raise ValueError("random_state must be non-negative.")
    if interactions.duplicated(["user_id", "book_id"]).any():
        raise ValueError("Interactions must have unique user_id/book_id pairs.")

    assignments = np.full(len(interactions), "train", dtype=object)
    for indices in interactions.groupby("user_id", sort=False).indices.values():
        count = len(indices)
        if count < 3 or not (validation_fraction or test_fraction):
            continue

        validation_count = (
            max(1, int(round(count * validation_fraction)))
            if validation_fraction
            else 0
        )
        test_count = (
            max(1, int(round(count * test_fraction))) if test_fraction else 0
        )
        while validation_count + test_count >= count:
            if validation_count >= test_count and validation_count > 0:
                validation_count -= 1
            elif test_count > 0:
                test_count -= 1
            else:
                break

        rng = np.random.default_rng(random_state + int(indices[0]))
        shuffled = rng.permutation(indices)
        if validation_count:
            assignments[shuffled[:validation_count]] = "validation"
        if test_count:
            start = validation_count
            assignments[shuffled[start : start + test_count]] = "test"

    result = {
        name: interactions.loc[assignments == name].reset_index(drop=True)
        for name in ("train", "validation", "test")
    }
    return result
