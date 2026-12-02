"""Dependency-light tests for Phase 3 ranking measures."""

from __future__ import annotations

import pytest

from ai.evaluation.recommendation_metrics import ranking_metrics, recommendation_diversity, relevant_books


def test_metrics_deduplicate_rankings_and_measure_coverage() -> None:
    metrics = ranking_metrics(
        {"u1": ["b1", "b1", "b2"], "u2": ["b3"]},
        {"u1": {"b1"}, "u2": {"missing"}},
        {"b1", "b2", "b3", "b4"},
        k=2,
    )

    assert metrics["precision_at_k"] == pytest.approx(0.25)
    assert metrics["recall_at_k"] == pytest.approx(0.5)
    assert metrics["coverage_at_k"] == pytest.approx(0.75)
    assert recommendation_diversity({"u1": ["b1", "b2"]}, lambda *_: 0.2) == pytest.approx(0.8)


def test_relevance_uses_source_rating_scale() -> None:
    import pandas as pd

    interactions = pd.DataFrame(
        [
            {"user_id": "u1", "book_id": "liked", "rating": 8},
            {"user_id": "u1", "book_id": "not-liked", "rating": 6},
        ]
    )

    assert relevant_books(interactions) == {"u1": {"liked"}}
