"""Sparse matrix-factorization collaborative recommender."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD

from ai.recommendation.common import BookId, ordered_ids, require_columns


class CollaborativeRecommender:
    """Use TruncatedSVD over a user-book interaction matrix.

    The model is deliberately unavailable for unknown users or matrices with
    fewer than two users/items.  Callers can then use popularity/content
    fallback instead of pretending sparse evidence is personalised.
    """

    def __init__(self, n_components: int = 32, random_state: int = 42) -> None:
        if n_components < 1 or random_state < 0:
            raise ValueError("n_components must be positive and random_state non-negative.")
        self.n_components = n_components
        self.random_state = random_state
        self._model: TruncatedSVD | None = None
        self._book_ids: list[BookId] = []
        self._user_vectors: dict[object, np.ndarray] = {}

    def fit(self, interactions: pd.DataFrame, book_ids: Iterable[BookId]) -> "CollaborativeRecommender":
        """Fit from training interactions only, retaining explicit and implicit signals."""
        require_columns(interactions, ["user_id", "book_id", "rating"], "interactions")
        self._book_ids = list(dict.fromkeys(book_ids))
        self._model, self._user_vectors = None, {}
        if not self._book_ids or interactions.empty:
            return self
        frame = interactions.loc[interactions["book_id"].isin(self._book_ids)].copy()
        frame["rating"] = pd.to_numeric(frame["rating"], errors="coerce").fillna(0.0)
        frame = frame.loc[frame["user_id"].notna()].copy()
        if frame.empty:
            return self
        users = list(dict.fromkeys(frame["user_id"]))
        if len(users) < 2 or len(self._book_ids) < 2:
            return self
        user_index = {user_id: index for index, user_id in enumerate(users)}
        item_index = {book_id: index for index, book_id in enumerate(self._book_ids)}
        # Explicit values become [0, 1]; implicit Book-Crossing activity is a
        # weak positive signal rather than a negative zero.
        explicit = frame.loc[frame["rating"] > 0, "rating"]
        maximum = max(float(explicit.max()), 1.0) if not explicit.empty else 1.0
        values = np.where(frame["rating"].to_numpy() > 0, frame["rating"].to_numpy() / maximum, 0.25)
        matrix = csr_matrix((values, ([user_index[value] for value in frame["user_id"]], [item_index[value] for value in frame["book_id"]])), shape=(len(users), len(self._book_ids)))
        rank = min(self.n_components, min(matrix.shape) - 1)
        if rank < 1:
            return self
        self._model = TruncatedSVD(n_components=rank, random_state=self.random_state)
        projected = self._model.fit_transform(matrix)
        self._user_vectors = {user_id: projected[index] for user_id, index in user_index.items()}
        return self

    @property
    def is_available(self) -> bool:
        return self._model is not None

    def score_all(self, user_id: object) -> dict[BookId, float]:
        """Reconstruct the known user's latent item preferences, or return zeros."""
        if self._model is None or user_id not in self._user_vectors:
            return dict.fromkeys(self._book_ids, 0.0)
        scores = self._user_vectors[user_id] @ self._model.components_
        return dict(zip(self._book_ids, map(float, scores), strict=True))

    def recommend(self, user_id: object, excluded: Iterable[BookId] = (), limit: int = 10) -> list[BookId]:
        return ordered_ids(self.score_all(user_id), excluded, limit)
