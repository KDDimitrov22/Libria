"""Recommendation business workflows independent of Flask controllers."""

from __future__ import annotations

from dataclasses import dataclass

from extensions import db
from repositories.recommendation_repository import RecommendationRepository
from ai.recommendation.hybrid import HybridRecommender, HybridWeights


@dataclass(frozen=True)
class RecommendedBook:
    """A display-ready recommendation returned to a future controller or API."""

    book_id: int
    score: float
    explanation: str


class RecommendationService:
    """Construct an on-demand hybrid model from the current catalogue snapshot.

    The current small-project implementation retrains only from database data
    at request time.  A later operational deployment should persist approved
    model artefacts and record their `MLModel` version in recommendation
    history; this service has no route or write-side effects.
    """

    def __init__(
        self,
        repository: RecommendationRepository | None = None,
        weights: HybridWeights | None = None,
    ) -> None:
        self._repository = repository or RecommendationRepository(db.session)
        self._weights = weights

    def recommend_for_user(self, user_id: int, limit: int = 10, *, author_ids=()) -> list[RecommendedBook]:
        """Return five or ten distinct books, falling back gracefully for new users."""
        if limit not in {5, 10}:
            raise ValueError("limit must be either 5 or 10.")
        books = self._repository.catalogue_frame()
        if books.empty:
            return []
        interactions = self._repository.ratings_frame()
        if interactions.empty:
            interactions = interactions.reindex(columns=["user_id", "book_id", "rating"])
        recommender = HybridRecommender(weights=self._weights).fit(
            books, interactions, use_catalogue_aggregates=True
        )
        if author_ids:
            recommender.favorite_author_books = self._repository.by_authors(author_ids)
        recommendations = recommender.recommend(
            user_id=user_id,
            liked_book_ids=self._repository.positive_book_ids(user_id),
            excluded=self._repository.excluded_book_ids(user_id),
            preferred_genres=self._repository.preferred_genres(user_id),
            limit=limit,
        )
        return [
            RecommendedBook(book_id=int(book_id), score=score, explanation=explanation)
            for book_id, score, explanation in recommendations
        ]

