"""Configurable score-normalised hybrid recommendation model."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import pandas as pd

from ai.recommendation.collaborative import CollaborativeRecommender
from ai.recommendation.common import BookId, normalize_scores, ordered_ids
from ai.recommendation.content import ContentRecommender
from ai.recommendation.popularity import PopularityRecommender


@dataclass(frozen=True)
class HybridWeights:
    """Explicit hybrid coefficients; selection must be validated, not assumed."""

    content: float = 0.45
    collaborative: float = 0.35
    popularity: float = 0.20

    def __post_init__(self) -> None:
        values = (self.content, self.collaborative, self.popularity)
        if any(value < 0 for value in values) or sum(values) <= 0:
            raise ValueError("Hybrid weights must be non-negative with a positive total.")

    def normalized(self) -> "HybridWeights":
        total = self.content + self.collaborative + self.popularity
        return HybridWeights(self.content / total, self.collaborative / total, self.popularity / total)


class HybridRecommender:
    """Combine independent recommendations after candidate-set normalization."""

    def __init__(self, weights: HybridWeights | None = None) -> None:
        self.weights = (weights or HybridWeights()).normalized()
        self.popularity = PopularityRecommender()
        self.content = ContentRecommender()
        self.collaborative = CollaborativeRecommender()
        self._book_ids: list[BookId] = []
        self.favorite_author_books: set[BookId] = set()

    def fit(self, books: pd.DataFrame, interactions: pd.DataFrame, *,
            use_catalogue_aggregates: bool = False) -> "HybridRecommender":
        """Train every component from the passed training split only."""
        self._book_ids = books["book_id"].tolist()
        self.popularity.fit(books, None if use_catalogue_aggregates else interactions)
        self.content.fit(books)
        self.collaborative.fit(interactions, self._book_ids)
        return self

    def score_all(self, user_id: object, liked_book_ids: Iterable[BookId], excluded: Iterable[BookId] = (), preferred_genres: Iterable[str] | None = None) -> tuple[dict[BookId, float], dict[BookId, dict[str, float]]]:
        """Return hybrid and named component scores for auditable explanations."""
        excluded_set = set(excluded)
        candidates = [book_id for book_id in self._book_ids if book_id not in excluded_set]
        popularity = normalize_scores(self.popularity.score_all(preferred_genres), candidates)
        affinity = self.content.score_all(liked_book_ids, preferred_genres)
        for book_id in self.favorite_author_books.intersection(affinity):
            affinity[book_id] += 0.25
        content = normalize_scores(affinity, candidates)
        collaborative = normalize_scores(self.collaborative.score_all(user_id), candidates)
        components = {
            book_id: {"popularity": popularity[book_id], "content": content[book_id], "collaborative": collaborative[book_id]}
            for book_id in candidates
        }
        scores = {
            book_id: self.weights.content * values["content"]
            + self.weights.collaborative * values["collaborative"]
            + self.weights.popularity * values["popularity"]
            for book_id, values in components.items()
        }
        return scores, components

    def recommend(self, user_id: object, liked_book_ids: Iterable[BookId], excluded: Iterable[BookId] = (), limit: int = 10, preferred_genres: Iterable[str] | None = None) -> list[tuple[BookId, float, str]]:
        """Produce distinct ranked books with explanation grounded in strongest evidence."""
        scores, components = self.score_all(user_id, liked_book_ids, excluded, preferred_genres)
        return [
            (book_id, scores[book_id], self._explanation(book_id, components[book_id], liked_book_ids))
            for book_id in ordered_ids(scores, (), limit)
        ]

    def _explanation(self, book_id: BookId, components: dict[str, float], liked_book_ids: Iterable[BookId]) -> str:
        if not any(score * getattr(self.weights, key) for key, score in components.items()):
            return "A catalogue discovery while your reading profile grows."
        source = max(components, key=lambda key: components[key] * getattr(self.weights, key))
        if source == "content" and components[source] > 0:
            if book_id in self.favorite_author_books:
                return "Written by one of your favourite authors."
            return self.content.explanation(book_id, liked_book_ids)
        if source == "collaborative" and components[source] > 0:
            return "Readers with similar rating patterns also enjoyed this book."
        return "Popular with readers and supported by its rating history."
