"""Leakage-safe offline ranking metrics for recommendation experiments."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
import math

import pandas as pd

from ai.recommendation.common import BookId


def relevant_books(interactions: pd.DataFrame, minimum_rating: float = 4.0) -> dict[object, set[BookId]]:
    """Select explicit positive holdout events; rating scale is inferred from data."""
    if interactions.empty:
        return {}
    required = {"user_id", "book_id", "rating"}
    missing = required - set(interactions.columns)
    if missing:
        raise ValueError(f"interactions is missing required columns: {', '.join(sorted(missing))}.")
    values = pd.to_numeric(interactions["rating"], errors="coerce")
    threshold = minimum_rating if values.max() <= 5 else minimum_rating * 2
    positive = interactions.loc[values >= threshold]
    return positive.groupby("user_id")["book_id"].agg(set).to_dict()


def ranking_metrics(recommendations: Mapping[object, Iterable[BookId]], relevant: Mapping[object, set[BookId]], catalogue_book_ids: Iterable[BookId], k: int) -> dict[str, float]:
    """Compute macro Precision/Recall/NDCG/MAP and catalogue coverage at K."""
    if k < 1:
        raise ValueError("k must be at least one.")
    users = [user_id for user_id, targets in relevant.items() if targets]
    if not users:
        return {"precision_at_k": 0.0, "recall_at_k": 0.0, "ndcg_at_k": 0.0, "map_at_k": 0.0, "coverage_at_k": 0.0, "evaluated_users": 0.0}
    precision: list[float] = []
    recall: list[float] = []
    ndcg: list[float] = []
    average_precision: list[float] = []
    recommended: set[BookId] = set()
    for user_id in users:
        ranked = list(dict.fromkeys(recommendations.get(user_id, [])))[:k]
        recommended.update(ranked)
        targets = relevant[user_id]
        hits = [item in targets for item in ranked]
        hit_count = sum(hits)
        precision.append(hit_count / k)
        recall.append(hit_count / len(targets))
        dcg = sum(1 / math.log2(index + 2) for index, hit in enumerate(hits) if hit)
        ideal = sum(1 / math.log2(index + 2) for index in range(min(k, len(targets))))
        ndcg.append(dcg / ideal if ideal else 0.0)
        running_hits = 0
        ap = 0.0
        for index, hit in enumerate(hits, start=1):
            if hit:
                running_hits += 1
                ap += running_hits / index
        average_precision.append(ap / min(k, len(targets)))
    catalogue = set(catalogue_book_ids)
    return {
        "precision_at_k": float(sum(precision) / len(precision)),
        "recall_at_k": float(sum(recall) / len(recall)),
        "ndcg_at_k": float(sum(ndcg) / len(ndcg)),
        "map_at_k": float(sum(average_precision) / len(average_precision)),
        "coverage_at_k": float(len(recommended & catalogue) / len(catalogue)) if catalogue else 0.0,
        "evaluated_users": float(len(users)),
    }


def recommendation_diversity(recommendations: Mapping[object, Iterable[BookId]], similarity: Callable[[BookId, BookId], float]) -> float:
    """Mean pairwise intra-list dissimilarity (one minus content cosine)."""
    values: list[float] = []
    for ranked in recommendations.values():
        items = list(dict.fromkeys(ranked))
        for index, first in enumerate(items):
            for second in items[index + 1 :]:
                values.append(1.0 - max(-1.0, min(1.0, similarity(first, second))))
    return float(sum(values) / len(values)) if values else 0.0
