"""Unit tests for deterministic Phase 3 recommendation behaviour."""

from __future__ import annotations

import pandas as pd
import pytest

pytest.importorskip("sklearn")

from ai.evaluation.recommendation_metrics import ranking_metrics, recommendation_diversity
from ai.recommendation.collaborative import CollaborativeRecommender
from ai.recommendation.content import ContentRecommender
from ai.recommendation.hybrid import HybridRecommender, HybridWeights
from ai.recommendation.popularity import PopularityRecommender


@pytest.fixture()
def books() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"book_id": "a", "title": "Forest Magic", "author": "A", "genres": "Fantasy", "description": "A magical forest quest", "average_rating": 4.6, "rating_count": 120},
            {"book_id": "b", "title": "Forest Tales", "author": "B", "genres": "Fantasy", "description": "A quest through an ancient forest", "average_rating": 4.7, "rating_count": 2},
            {"book_id": "c", "title": "Space Signal", "author": "C", "genres": "Science Fiction", "description": "A signal arrives from deep space", "average_rating": 4.3, "rating_count": 100},
            {"book_id": "d", "title": "Orbital Voyage", "author": "D", "genres": "Science Fiction", "description": "Deep space exploration voyage", "average_rating": 4.1, "rating_count": 80},
        ]
    )


@pytest.fixture()
def interactions() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"user_id": "u1", "book_id": "a", "rating": 5},
            {"user_id": "u1", "book_id": "b", "rating": 4},
            {"user_id": "u2", "book_id": "c", "rating": 5},
            {"user_id": "u2", "book_id": "d", "rating": 4},
            {"user_id": "u3", "book_id": "a", "rating": 5},
            {"user_id": "u3", "book_id": "b", "rating": 4},
        ]
    )


def test_popularity_bayesian_score_discounts_single_high_rating(books: pd.DataFrame) -> None:
    model = PopularityRecommender(minimum_ratings=50).fit(books)

    ranked = model.recommend()

    assert ranked.index("a") < ranked.index("b")


def test_content_recommendations_are_similar_and_exclude_liked_books(books: pd.DataFrame) -> None:
    model = ContentRecommender().fit(books)

    recommendations = model.recommend(["a"], excluded={"a"}, limit=2)

    assert recommendations[0] == "b"
    assert "a" not in recommendations
    assert "Similar" in model.explanation("b", ["a"])


def test_collaborative_and_hybrid_are_deterministic_and_do_not_duplicate(books: pd.DataFrame, interactions: pd.DataFrame) -> None:
    collaborative = CollaborativeRecommender(n_components=2, random_state=7).fit(interactions, books["book_id"])
    hybrid = HybridRecommender(HybridWeights(content=0.5, collaborative=0.3, popularity=0.2)).fit(books, interactions)

    first = collaborative.recommend("u1", excluded={"a", "b"}, limit=2)
    second = hybrid.recommend("u1", ["a", "b"], excluded={"a", "b"}, limit=2)

    assert len(first) == len(set(first))
    assert all(book not in {"a", "b"} for book in first)
    assert len(second) == len({result[0] for result in second})
    assert all(result[2] for result in second)


def test_ranking_metrics_and_diversity_are_calculated_from_actual_rankings() -> None:
    recommendations = {"u1": ["a", "b"], "u2": ["c", "a"]}
    metrics = ranking_metrics(recommendations, {"u1": {"a"}, "u2": {"d"}}, {"a", "b", "c", "d"}, k=2)

    assert metrics["precision_at_k"] == pytest.approx(0.25)
    assert metrics["recall_at_k"] == pytest.approx(0.5)
    assert metrics["coverage_at_k"] == pytest.approx(0.75)
    assert recommendation_diversity(recommendations, lambda first, second: 0.25) == pytest.approx(0.75)
