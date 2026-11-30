"""Dataset summaries and reproducible EDA charts."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


def summarize_dataset(
    books: pd.DataFrame,
    users: pd.DataFrame,
    interactions: pd.DataFrame,
    genres: pd.DataFrame,
    cleaning_stats: dict[str, dict[str, int]],
    split_stats: dict[str, int],
    *,
    reference_year: int,
    random_state: int,
) -> dict[str, object]:
    explicit = interactions.loc[~interactions["is_implicit"], "rating"]
    year_counts = books["publication_year"].dropna().astype(int).value_counts()
    genre_counts = genres["genre"].value_counts()
    activity = interactions.groupby("user_id").size()
    return {
        "source": "Book-Crossing-compatible CSV inputs",
        "reference_year": reference_year,
        "random_state": random_state,
        "counts": {
            "books": int(len(books)),
            "users": int(len(users)),
            "interactions": int(len(interactions)),
            "explicit_interactions": int((~interactions["is_implicit"]).sum()),
            "implicit_interactions": int(interactions["is_implicit"].sum()),
            "genre_assignments": int(len(genres)),
            "users_with_interactions": int(activity.size),
        },
        "cleaning": cleaning_stats,
        "splits": split_stats,
        "ratings": {
            "explicit_mean": float(explicit.mean()) if not explicit.empty else None,
            "explicit_median": float(explicit.median()) if not explicit.empty else None,
            "rating_counts": {
                format(float(rating), "g"): int(count)
                for rating, count in interactions["rating"].value_counts().sort_index().items()
            },
        },
        "publication_years": {
            "available": int(year_counts.sum()),
            "missing": int(books["publication_year"].isna().sum()),
            "minimum": int(year_counts.index.min()) if not year_counts.empty else None,
            "maximum": int(year_counts.index.max()) if not year_counts.empty else None,
            "counts": {str(int(year)): int(count) for year, count in year_counts.sort_index().items()},
        },
        "genres": {
            "available": bool(len(genres)),
            "unique_count": int(genre_counts.size),
            "top_counts": {
                str(name): int(count) for name, count in genre_counts.head(20).items()
            },
        },
        "user_activity": {
            "mean": float(activity.mean()) if not activity.empty else None,
            "median": float(activity.median()) if not activity.empty else None,
            "maximum": int(activity.max()) if not activity.empty else 0,
            "percentiles": {
                str(percentile): float(activity.quantile(percentile))
                for percentile in (0.5, 0.9, 0.99)
            }
            if not activity.empty
            else {},
        },
    }


def _save_empty_chart(path: Path, title: str, message: str) -> None:
    figure, axis = plt.subplots(figsize=(8, 4.5))
    axis.set_title(title)
    axis.text(0.5, 0.5, message, ha="center", va="center", transform=axis.transAxes)
    axis.set_axis_off()
    figure.tight_layout()
    figure.savefig(path, dpi=140)
    plt.close(figure)


def create_eda_charts(
    books: pd.DataFrame,
    interactions: pd.DataFrame,
    genres: pd.DataFrame,
    output_dir: str | Path,
) -> list[Path]:
    """Write ratings, publication-year, genre, and user-activity distributions."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []

    rating_path = destination / "ratings_distribution.png"
    if interactions.empty:
        _save_empty_chart(rating_path, "Ratings distribution", "No interactions available")
    else:
        counts = interactions["rating"].value_counts().sort_index()
        figure, axis = plt.subplots(figsize=(8, 4.5))
        axis.bar(counts.index.astype(str), counts.values)
        axis.set(title="Ratings distribution (0 = implicit)", xlabel="Rating", ylabel="Interactions")
        figure.tight_layout()
        figure.savefig(rating_path, dpi=140)
        plt.close(figure)
    outputs.append(rating_path)

    year_path = destination / "publication_years.png"
    years = books["publication_year"].dropna()
    if years.empty:
        _save_empty_chart(year_path, "Publication years", "No valid publication years available")
    else:
        figure, axis = plt.subplots(figsize=(9, 4.5))
        axis.hist(years.astype(int), bins=30)
        axis.set(title="Publication year distribution", xlabel="Publication year", ylabel="Books")
        figure.tight_layout()
        figure.savefig(year_path, dpi=140)
        plt.close(figure)
    outputs.append(year_path)

    genre_path = destination / "genres.png"
    top_genres = genres["genre"].value_counts().head(20)
    if top_genres.empty:
        _save_empty_chart(genre_path, "Genres", "The source dataset does not provide genre labels")
    else:
        figure, axis = plt.subplots(figsize=(9, 6))
        top_genres.sort_values().plot.barh(ax=axis)
        axis.set(title="Top genres", xlabel="Books", ylabel="Genre")
        figure.tight_layout()
        figure.savefig(genre_path, dpi=140)
        plt.close(figure)
    outputs.append(genre_path)

    activity_path = destination / "user_activity.png"
    activity = interactions.groupby("user_id").size()
    if activity.empty:
        _save_empty_chart(activity_path, "User activity", "No user interactions available")
    else:
        figure, axis = plt.subplots(figsize=(8, 4.5))
        axis.hist(activity, bins=40, log=True)
        axis.set(title="Interactions per user", xlabel="Interactions", ylabel="Users (log scale)")
        figure.tight_layout()
        figure.savefig(activity_path, dpi=140)
        plt.close(figure)
    outputs.append(activity_path)
    return outputs


def write_json(data: dict[str, object], path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as output:
        json.dump(data, output, ensure_ascii=False, indent=2, allow_nan=False)
        output.write("\n")
    return destination
