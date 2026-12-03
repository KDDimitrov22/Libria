"""Resolve ranked results to displayable catalogue records."""
from extensions import db
from repositories.recommendation_repository import RecommendationRepository
from services.reader_service import ReaderService


def recommendations_for_display(user_id, limit):
    repo = RecommendationRepository(db.session)
    reader = ReaderService()
    try:
        from ai.recommendation.hybrid import HybridWeights
        from services.recommendation_service import RecommendationService
    except ModuleNotFoundError as exc:
        if exc.name.split(".")[0] not in {"sklearn", "scipy"}:
            raise
        from ai.recommendation.popularity import PopularityRecommender
        model = PopularityRecommender().fit(repo.catalogue_frame())
        ids = model.recommend(repo.excluded_book_ids(user_id), limit, repo.preferred_genres(user_id))
        books = repo.books_by_id(ids)
        return [(books[i], "Catalogue popularity ranking.") for i in ids if i in books], (
            "Showing popularity picks while personalised recommendations are unavailable."
        )
    service = RecommendationService(repo, HybridWeights(**reader.weights(user_id)))
    results = service.recommend_for_user(user_id, limit, author_ids=reader.preferences(user_id)["author_ids"])
    books = repo.books_by_id([item.book_id for item in results])
    return [(books[item.book_id], item.explanation) for item in results if item.book_id in books], None
