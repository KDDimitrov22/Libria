"""Bayesian popularity baseline that discounts tiny rating samples."""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from ai.recommendation.common import BookId, ordered_ids, require_columns, split_labels


class PopularityRecommender:
    """Rank books using a Bayesian weighted rating.

    The score is ``(v / (v + m))R + (m / (v + m))C`` where ``R`` is the book
    mean rating, ``v`` its count, ``C`` the catalogue-wide mean, and ``m`` a
    configurable minimum-evidence threshold.  By default ``m`` is the 60th
    percentile of observed rating counts.  This provides a transparent,
    statistically defensible cold-start baseline without treating a single
    five-star rating as conclusive.
    """

    def __init__(self, minimum_ratings: float | None = None) -> None:
        if minimum_ratings is not None and minimum_ratings < 0:
            raise ValueError("minimum_ratings must be non-negative.")
        self.minimum_ratings = minimum_ratings
        self._scores: dict[BookId, float] = {}
        self._genres: dict[BookId, set[str]] = {}
        self.global_mean = 0.0
        self.evidence_threshold = 0.0

    def fit(self, books: pd.DataFrame, interactions: pd.DataFrame | None = None) -> "PopularityRecommender":
        """Fit solely from training interactions when supplied, else catalogue aggregates."""
        require_columns(books, ["book_id"], "books")
        source = books.copy()
        source["rating_count"] = pd.to_numeric(
            source["rating_count"] if "rating_count" in source else pd.Series(0.0, index=source.index),
            errors="coerce",
        ).fillna(0.0)
        source["average_rating"] = pd.to_numeric(
            source["average_rating"] if "average_rating" in source else pd.Series(0.0, index=source.index),
            errors="coerce",
        ).fillna(0.0)

        if interactions is not None and not interactions.empty:
            require_columns(interactions, ["book_id", "rating"], "interactions")
            explicit = interactions.loc[pd.to_numeric(interactions["rating"], errors="coerce") > 0].copy()
            if not explicit.empty:
                explicit["rating"] = pd.to_numeric(explicit["rating"], errors="coerce")
                # Book-Crossing ratings are 1..10; app ratings are 1..5.
                scale = 5.0 if explicit["rating"].max() <= 5 else 10.0
                grouped = explicit.groupby("book_id")["rating"].agg(["mean", "count"])
                source = source.drop(columns=["average_rating", "rating_count"]).merge(
                    grouped, left_on="book_id", right_index=True, how="left"
                )
                source["average_rating"] = source["mean"].fillna(0.0) / scale
                source["rating_count"] = source["count"].fillna(0.0)

        rated = source.loc[source["rating_count"] > 0]
        self.global_mean = float(
            (rated["average_rating"] * rated["rating_count"]).sum() / rated["rating_count"].sum()
        ) if not rated.empty else 0.0
        self.evidence_threshold = (
            float(self.minimum_ratings)
            if self.minimum_ratings is not None
            else max(10.0, float(rated["rating_count"].quantile(0.60)) if not rated.empty else 10.0)
        )
        denominator = source["rating_count"] + self.evidence_threshold
        source["popularity_score"] = (
            (source["rating_count"] / denominator.replace(0, 1)) * source["average_rating"]
            + (self.evidence_threshold / denominator.replace(0, 1)) * self.global_mean
        )
        # A book with no observations has no popularity evidence.  The usual
        # Bayesian formula returns the prior mean for v=0, which would make
        # every unreviewed title outrank any below-average rated title.
        source.loc[source["rating_count"] == 0, "popularity_score"] = 0.0
        self._scores = dict(zip(source["book_id"], source["popularity_score"], strict=True))
        self._genres = {
            row.book_id: split_labels(getattr(row, "genres", ""))
            for row in source.itertuples(index=False)
        }
        return self

    def score_all(self, preferred_genres: Iterable[str] | None = None) -> dict[BookId, float]:
        """Return scores, optionally prioritising a new reader's selected genres."""
        preferred = {str(value).casefold() for value in (preferred_genres or [])}
        if not preferred:
            return self._scores.copy()
        return {
            book_id: score * (1.05 if self._genres.get(book_id, set()) & preferred else 1.0)
            for book_id, score in self._scores.items()
        }

    def recommend(self, excluded: Iterable[BookId] = (), limit: int = 10, preferred_genres: Iterable[str] | None = None) -> list[BookId]:
        """Return a deterministic, de-duplicated popularity fallback."""
        return ordered_ids(self.score_all(preferred_genres), excluded, limit)
