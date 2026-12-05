"""Resolve ranked results to displayable catalogue records."""
from extensions import db
from repositories.recommendation_repository import RecommendationRepository
from services.reader_service import ReaderService
from models import RecommendationHistory
from sqlalchemy import select


def record_discoveries(uid, picks):
    """Keep the first actual delivery of each edition for reading challenges."""
    if picks:
        ReaderService().repo.lock_reader(uid)
        known = set(db.session.scalars(select(RecommendationHistory.book_id).filter_by(
            user_id=uid, batch_id="first-delivery").where(
                RecommendationHistory.book_id.in_([b.id for b, _ in picks]))))
        for rank, (book, reason) in enumerate(picks, 1):
            if book.id not in known:
                db.session.add(RecommendationHistory(user_id=uid, book_id=book.id, batch_id="first-delivery",
                                                     rank=rank, explanation=reason))
        db.session.commit()
    return picks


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
        return record_discoveries(user_id, [(books[i], "Catalogue popularity ranking.") for i in ids if i in books]), (
            "Showing popularity picks while personalised recommendations are unavailable."
        )
    service = RecommendationService(repo, HybridWeights(**reader.weights(user_id)))
    results = service.recommend_for_user(user_id, limit, author_ids=reader.preferences(user_id)["author_ids"])
    books = repo.books_by_id([item.book_id for item in results])
    return record_discoveries(user_id, [(books[item.book_id], item.explanation)
                                      for item in results if item.book_id in books]), None
