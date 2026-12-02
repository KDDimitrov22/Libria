"""Run a reproducible, leakage-safe Book-Crossing ranking experiment."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from ai.evaluation.recommendation_metrics import (
    ranking_metrics,
    relevant_books,
)
from ai.recommendation.collaborative import CollaborativeRecommender
from ai.recommendation.content import ContentRecommender
from ai.recommendation.hybrid import HybridWeights
from ai.recommendation.popularity import PopularityRecommender


WEIGHT_GRID = [
    HybridWeights(content, collaborative, 1.0 - content - collaborative)
    for content in (0.2, 0.4, 0.6)
    for collaborative in (0.2, 0.4, 0.6)
    if content + collaborative < 1.0
]


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalise_candidate_scores(scores: np.ndarray, candidate_mask: np.ndarray) -> np.ndarray:
    """Apply the same per-user candidate min-max transform as HybridRecommender."""
    result = np.zeros_like(scores, dtype=np.float64)
    values = scores[candidate_mask]
    if values.size == 0 or np.allclose(values, 0.0):
        return result
    low, high = float(values.min()), float(values.max())
    result[candidate_mask] = 1.0 if np.isclose(low, high) else (values - low) / (high - low)
    return result


def _top_k(book_ids: np.ndarray, scores: np.ndarray, candidate_mask: np.ndarray, k: int) -> list[object]:
    """Extract a deterministic top K without sorting the entire catalogue."""
    indices = np.flatnonzero(candidate_mask)
    if not len(indices):
        return []
    candidate_scores = scores[indices]
    count = min(k, len(indices))
    if len(indices) > count:
        selected = np.argpartition(-candidate_scores, count - 1)[:count]
        threshold = float(candidate_scores[selected].min())
        above = np.flatnonzero(candidate_scores > threshold)
        ties = np.flatnonzero(candidate_scores == threshold)
        ties = sorted(ties, key=lambda offset: str(book_ids[indices[offset]]))
        selected = np.concatenate((above, ties[: count - len(above)]))
    else:
        selected = np.arange(len(indices))
    chosen = indices[selected]
    order = sorted(chosen, key=lambda index: (-float(scores[index]), str(book_ids[index])))
    return [book_ids[index] for index in order]


def _sample_targets(
    targets: dict[object, set[object]], maximum_users: int | None, random_state: int
) -> dict[object, set[object]]:
    """Select a reproducible user cohort while retaining every user's holdout labels."""
    users = sorted(targets, key=str)
    if maximum_users is not None and len(users) > maximum_users:
        generator = np.random.default_rng(random_state)
        selected = set(generator.choice(len(users), size=maximum_users, replace=False).tolist())
        users = [user_id for index, user_id in enumerate(users) if index in selected]
    return {user_id: targets[user_id] for user_id in users}


def _prepare_models(
    books: pd.DataFrame, train: pd.DataFrame
) -> tuple[PopularityRecommender, ContentRecommender, CollaborativeRecommender]:
    """Fit each base model once from train, then reuse it across users and weights."""
    book_ids = books["book_id"].tolist()
    popularity = PopularityRecommender().fit(books, train)
    content = ContentRecommender().fit(books)
    collaborative = CollaborativeRecommender().fit(train, book_ids)
    return popularity, content, collaborative


def _user_histories(train: pd.DataFrame) -> tuple[dict[object, set[object]], dict[object, set[object]]]:
    """Return training-only seen and positive item histories."""
    seen = train.groupby("user_id")["book_id"].agg(set).to_dict() if not train.empty else {}
    positives = relevant_books(train)
    return seen, positives


def _score_users(
    *,
    books: pd.DataFrame,
    train: pd.DataFrame,
    holdout: pd.DataFrame,
    k: int,
    random_state: int,
    maximum_users: int | None,
    weights_to_score: Iterable[HybridWeights],
) -> tuple[dict[str, dict[str, float]], dict[str, HybridWeights], dict[str, float]]:
    """Compute base rankings once per user, then score baselines and weight trials."""
    targets = _sample_targets(relevant_books(holdout), maximum_users, random_state)
    if not targets:
        raise ValueError("The holdout contains no positive explicit ratings to evaluate.")
    popularity, content, collaborative = _prepare_models(books, train)
    seen, positives = _user_histories(train)
    book_ids = books["book_id"].to_numpy()
    book_index = {book_id: index for index, book_id in enumerate(book_ids)}
    popularity_values = popularity.score_all()
    popularity_array = np.fromiter(popularity_values.values(), dtype=np.float64)

    metrics_inputs: dict[str, dict[object, list[object]]] = {
        "popularity": {}, "content": {}, "collaborative": {}
    }
    weights_by_key = {f"{weight.content:.1f}/{weight.collaborative:.1f}/{weight.popularity:.1f}": weight for weight in weights_to_score}
    hybrid_inputs: dict[str, dict[object, list[object]]] = {key: {} for key in weights_by_key}

    for user_id in sorted(targets, key=str):
        candidate_mask = np.ones(len(book_ids), dtype=bool)
        for item_id in seen.get(user_id, set()):
            index = book_index.get(item_id)
            if index is not None:
                candidate_mask[index] = False

        liked_ids = positives.get(user_id, set())
        content_values = content.score_all(liked_ids)
        collaborative_values = collaborative.score_all(user_id)
        content_array = np.fromiter(content_values.values(), dtype=np.float64)
        collaborative_array = np.fromiter(collaborative_values.values(), dtype=np.float64)
        normalized = {
            "content": _normalise_candidate_scores(content_array, candidate_mask),
            "collaborative": _normalise_candidate_scores(collaborative_array, candidate_mask),
            "popularity": _normalise_candidate_scores(popularity_array, candidate_mask),
        }

        for name in metrics_inputs:
            metrics_inputs[name][user_id] = _top_k(book_ids, normalized[name], candidate_mask, k)
        for key, weight in weights_by_key.items():
            combined = (
                weight.content * normalized["content"]
                + weight.collaborative * normalized["collaborative"]
                + weight.popularity * normalized["popularity"]
            )
            hybrid_inputs[key][user_id] = _top_k(book_ids, combined, candidate_mask, k)

    evaluated = {**metrics_inputs, **{f"hybrid:{key}": value for key, value in hybrid_inputs.items()}}
    all_targets = targets
    results: dict[str, dict[str, float]] = {}
    for method, rankings in evaluated.items():
        results[method] = ranking_metrics(rankings, all_targets, book_ids, k)

    # Diversity is computed from actual content cosine similarity among the
    # returned top-K items. Cache item pairs because lists overlap substantially.
    pair_cache: dict[tuple[object, object], float] = {}

    def item_similarity(first: object, second: object) -> float:
        pair = tuple(sorted((first, second), key=str))
        if pair not in pair_cache:
            pair_cache[pair] = content.item_similarity(*pair)
        return pair_cache[pair]

    for method, rankings in evaluated.items():
        pairwise: list[float] = []
        for ranked in rankings.values():
            for index, first in enumerate(ranked):
                for second in ranked[index + 1 :]:
                    pairwise.append(1.0 - max(-1.0, min(1.0, item_similarity(first, second))))
        results[method]["diversity"] = float(sum(pairwise) / len(pairwise)) if pairwise else 0.0

    return results, weights_by_key, {"eligible_users": float(len(relevant_books(holdout))), "evaluated_users": float(len(targets))}


def select_hybrid_weights(
    books: pd.DataFrame,
    train: pd.DataFrame,
    validation: pd.DataFrame,
    k: int,
    *,
    maximum_users: int | None = 500,
    random_state: int = 42,
) -> tuple[HybridWeights, dict[str, float]]:
    """Select weights on validation NDCG using one cached fit and a fixed grid."""
    results, weights_by_key, _ = _score_users(
        books=books,
        train=train,
        holdout=validation,
        k=k,
        random_state=random_state,
        maximum_users=maximum_users,
        weights_to_score=WEIGHT_GRID,
    )
    chosen_key = max(
        weights_by_key,
        key=lambda key: (
            results[f"hybrid:{key}"]["ndcg_at_k"],
            results[f"hybrid:{key}"]["map_at_k"],
            weights_by_key[key].content,
            weights_by_key[key].collaborative,
        ),
    )
    return weights_by_key[chosen_key], results[f"hybrid:{chosen_key}"]


def run_experiment(
    processed_dir: str | Path,
    export_dir: str | Path,
    output_path: str | Path,
    k: int = 10,
    *,
    maximum_users: int | None = 500,
    random_state: int = 42,
) -> dict[str, object]:
    """Tune weights on validation and evaluate all methods on a held-out test cohort."""
    if k not in {5, 10}:
        raise ValueError("k must be 5 or 10.")
    if maximum_users is not None and maximum_users < 1:
        raise ValueError("maximum_users must be positive or None.")
    processed, exports = Path(processed_dir), Path(export_dir)
    books_path = processed / "books.csv"
    train_path, validation_path, test_path = (exports / name for name in ("train.csv", "validation.csv", "test.csv"))
    books = pd.read_csv(books_path, dtype={"book_id": str}).fillna("")
    train = pd.read_csv(train_path, dtype={"user_id": str, "book_id": str})
    validation = pd.read_csv(validation_path, dtype={"user_id": str, "book_id": str})
    test = pd.read_csv(test_path, dtype={"user_id": str, "book_id": str})
    if validation.empty or test.empty:
        raise ValueError("Validation and test exports need holdout interactions to evaluate recommendations.")

    chosen_weights, validation_metrics = select_hybrid_weights(
        books, train, validation, k, maximum_users=maximum_users, random_state=random_state
    )
    test_results, _, test_cohort = _score_users(
        books=books,
        train=train,
        holdout=test,
        k=k,
        random_state=random_state + 1,
        maximum_users=maximum_users,
        weights_to_score=[chosen_weights],
    )
    hybrid_key = f"{chosen_weights.content:.1f}/{chosen_weights.collaborative:.1f}/{chosen_weights.popularity:.1f}"
    test_results = {
        name: test_results[name] if name != "hybrid" else test_results[f"hybrid:{hybrid_key}"]
        for name in ("popularity", "content", "collaborative", "hybrid")
    }
    report: dict[str, object] = {
        "environment": {
            "python": __import__("platform").python_version(),
            "numpy": importlib.metadata.version("numpy"),
            "pandas": importlib.metadata.version("pandas"),
            "scipy": importlib.metadata.version("scipy"),
            "scikit_learn": importlib.metadata.version("scikit-learn"),
        },
        "dataset": {
            "name": "Book-Crossing",
            "raw_files": [
                {"name": path.name, "sha256": _file_sha256(path)}
                for path in sorted((Path(__file__).resolve().parents[1] / "datasets" / "raw").glob("*.csv"))
            ],
            "processed_books": int(len(books)),
            "train_interactions": int(len(train)),
            "validation_interactions": int(len(validation)),
            "test_interactions": int(len(test)),
        },
        "protocol": {
            "split": "seeded per-user random holdout; source has no timestamps",
            "seed": random_state,
            "training_data": "train.csv only",
            "weight_selection": "maximum validation NDCG@K; fixed deterministic grid",
            "test_data": "test.csv evaluated once after weight selection",
            "candidate_catalogue": "full processed book catalogue; each user's training interactions excluded",
            "cohort_sampling": f"uniform seeded sample capped at {maximum_users} users with at least one explicitly positive holdout; None means all eligible users",
            "k": k,
        },
        "validation": {
            "chosen_hybrid_weights": chosen_weights.__dict__,
            "best_hybrid_metrics": validation_metrics,
        },
        "test_cohort": test_cohort,
        "test": test_results,
    }
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report


def main() -> None:
    root = Path(__file__).resolve().parents[1] / "datasets"
    parser = argparse.ArgumentParser(description="Evaluate Libria Phase 3 recommenders.")
    parser.add_argument("--processed-dir", type=Path, default=root / "processed")
    parser.add_argument("--export-dir", type=Path, default=root / "exports")
    parser.add_argument("--output", type=Path, default=root / "exports" / "recommendation_metrics.json")
    parser.add_argument("--k", type=int, choices=(5, 10), default=10)
    parser.add_argument("--maximum-users", type=int, default=500, help="Seeded evaluated-user cap; use 0 for all eligible users.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    report = run_experiment(
        args.processed_dir,
        args.export_dir,
        args.output,
        args.k,
        maximum_users=args.maximum_users or None,
        random_state=args.seed,
    )
    print(f"Evaluation complete. Results written to {args.output}")
    print(json.dumps(report["test"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
