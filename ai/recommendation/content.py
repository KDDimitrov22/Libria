"""TF-IDF content recommender based on catalogue metadata."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ai.recommendation.common import BookId, ordered_ids, require_columns, split_labels, text


class ContentRecommender:
    """Build an item profile from title, authors, genres, and description."""

    METADATA_COLUMNS = ("title", "author", "authors", "genres", "description", "themes", "keywords", "publisher")

    def __init__(self, max_features: int = 20_000) -> None:
        if max_features < 1:
            raise ValueError("max_features must be positive.")
        self._vectorizer = TfidfVectorizer(stop_words="english", max_features=max_features, ngram_range=(1, 2))
        self._matrix = None
        self._book_ids: list[BookId] = []
        self._id_to_index: dict[BookId, int] = {}
        self._books = pd.DataFrame()

    def fit(self, books: pd.DataFrame) -> "ContentRecommender":
        """Fit the vectorizer on catalogue metadata only; no test interactions enter it."""
        require_columns(books, ["book_id"], "books")
        if books["book_id"].duplicated().any():
            raise ValueError("books must contain unique book_id values.")
        self._books = books.copy().reset_index(drop=True)
        if self._books.empty:
            raise ValueError("books must contain at least one catalogue item.")
        documents = self._books.apply(self._document, axis=1)
        analyze = self._vectorizer.build_analyzer()
        if any(analyze(document) for document in documents):
            self._matrix = self._vectorizer.fit_transform(documents)
        else:
            from scipy.sparse import csr_matrix
            self._matrix = csr_matrix((len(documents), 1))
        self._book_ids = self._books["book_id"].tolist()
        self._id_to_index = {book_id: index for index, book_id in enumerate(self._book_ids)}
        return self

    @classmethod
    def _document(cls, row: pd.Series) -> str:
        values = [text(row.get(column, "")) for column in cls.METADATA_COLUMNS]
        # Repeating title/author makes the fields robust to short descriptions.
        return " ".join([values[0], values[0], values[1] or values[2], values[1] or values[2], *values[3:]])

    def score_all(self, liked_book_ids: Iterable[BookId], preferred_genres: Iterable[str] | None = None) -> dict[BookId, float]:
        """Score each item against the mean profile of known positive interactions."""
        self._ensure_fitted()
        liked_indices = [self._id_to_index[book_id] for book_id in dict.fromkeys(liked_book_ids) if book_id in self._id_to_index]
        if liked_indices:
            profile = np.asarray(self._matrix[liked_indices].mean(axis=0))
            values = cosine_similarity(profile, self._matrix).ravel()
        else:
            values = np.zeros(len(self._book_ids))
        preferred = {str(value).casefold() for value in (preferred_genres or [])}
        if preferred:
            values = values + np.array([
                0.08 if split_labels(self._books.iloc[index].get("genres", "")) & preferred else 0.0
                for index in range(len(self._books))
            ])
        return dict(zip(self._book_ids, map(float, values), strict=True))

    def recommend(self, liked_book_ids: Iterable[BookId], excluded: Iterable[BookId] = (), limit: int = 10, preferred_genres: Iterable[str] | None = None) -> list[BookId]:
        return ordered_ids(self.score_all(liked_book_ids, preferred_genres), excluded, limit)

    def explanation(self, candidate_id: BookId, liked_book_ids: Iterable[BookId]) -> str:
        """Give a human-readable reason rooted in the closest liked catalogue item."""
        self._ensure_fitted()
        candidate_index = self._id_to_index.get(candidate_id)
        liked_indices = [self._id_to_index[book_id] for book_id in liked_book_ids if book_id in self._id_to_index]
        if candidate_index is None or not liked_indices:
            return "Matches your selected literary preferences."
        similarities = cosine_similarity(self._matrix[candidate_index], self._matrix[liked_indices]).ravel()
        closest_index = liked_indices[int(similarities.argmax())]
        closest_title = text(self._books.iloc[closest_index].get("title", "a book you liked")) or "a book you liked"
        candidate_genres = split_labels(self._books.iloc[candidate_index].get("genres", ""))
        closest_genres = split_labels(self._books.iloc[closest_index].get("genres", ""))
        if candidate_genres & closest_genres:
            return f"Similar genre and themes to {closest_title}."
        return f"Similar title, author, or description to {closest_title}."

    def item_similarity(self, first_id: BookId, second_id: BookId) -> float:
        """Return content cosine similarity for diversity evaluation."""
        self._ensure_fitted()
        first, second = self._id_to_index.get(first_id), self._id_to_index.get(second_id)
        if first is None or second is None:
            return 0.0
        return float(cosine_similarity(self._matrix[first], self._matrix[second])[0, 0])

    def _ensure_fitted(self) -> None:
        if self._matrix is None:
            raise RuntimeError("ContentRecommender.fit must be called before scoring.")
