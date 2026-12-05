"""Coordinate shelf changes, preferences, and recent views."""
from datetime import UTC, datetime

from models import Favorite, Rating, ReadingHistory, ReadingStatus
from models.reader import RecentView
from repositories.reader_repository import ReaderRepository


class ReaderService:
    MODES = {
        "balanced": (0.4, 0.4, 0.2),
        "content": (0.75, 0.15, 0.1),
        "collaborative": (0.15, 0.75, 0.1),
        "popularity": (0.1, 0.15, 0.75),
    }

    def __init__(self):
        self.repo = ReaderRepository()

    def library(self, user_id):
        result = {status.value: [] for status in ReadingStatus}
        for entry in self.repo.rows(ReadingHistory, user_id):
            result[entry.status.value].append(entry.book)
        result["favorites"] = [entry.book for entry in self.repo.rows(Favorite, user_id)]
        result["ratings"] = self.repo.rows(Rating, user_id)
        return result

    def recent(self, user_id, limit=6):
        return self.repo.recent(user_id, limit)

    def history(self, user_id):
        return self.repo.rows(ReadingHistory, user_id)

    def preferences(self, user_id):
        return self.repo.preferences(user_id)

    def preference_choices(self):
        return self.repo.preference_choices()

    def weights(self, user_id):
        values = self.MODES[self.preferences(user_id)["mode"]]
        return dict(zip(("content", "collaborative", "popularity"), values))

    def save_preferences(self, user_id, genres, authors, mode):
        if mode not in self.MODES:
            raise ValueError("Select a recommendation preference.")
        try:
            genres, authors = {int(i) for i in genres}, {int(i) for i in authors}
        except ValueError:
            raise ValueError("Choose valid authors and genres.") from None
        if any(i < 1 or i > 2147483647 for i in genres | authors):
            raise ValueError("Choose valid authors and genres.")
        self.repo.save_preferences(user_id, genres, authors, mode)

    def record_view(self, user_id, book_id):
        self.repo.lock_reader(user_id)
        self.repo.session.merge(RecentView(user_id=user_id, book_id=book_id, viewed_at=datetime.now(UTC)))
        self.repo.session.commit()

    def book_state(self, user_id, book_id):
        rating = self.repo.interaction(Rating, user_id, book_id)
        entry = self.repo.interaction(ReadingHistory, user_id, book_id)
        return dict(favorite=self.repo.interaction(Favorite, user_id, book_id) is not None,
                    score=rating.score if rating else None, status=entry.status.value if entry else "")

    def _book(self, user_id, book_id):
        self.repo.lock_reader(user_id)
        book = self.repo.book_for_update(book_id)
        if book is None:
            raise LookupError("Book not found.")
        return book

    def favorite(self, user_id, book_id, saved):
        if saved not in ("1", "0"):
            raise ValueError("Choose whether to save this book.")
        self._book(user_id, book_id)
        existing = self.repo.interaction(Favorite, user_id, book_id)
        if saved == "1" and existing is None:
            self.repo.session.add(Favorite(user_id=user_id, book_id=book_id))
        elif saved == "0" and existing:
            self.repo.session.delete(existing)
        self.repo.session.commit()

    def rate(self, user_id, book_id, score):
        if score not in ("1", "2", "3", "4", "5"):
            raise ValueError("Select a rating between 1 and 5.")
        book = self._book(user_id, book_id)
        rating = self.repo.interaction(Rating, user_id, book_id)
        value = int(score)
        total = book.average_rating * book.rating_count
        if rating:
            total -= rating.score
            rating.score = value
        else:
            book.rating_count += 1
            self.repo.session.add(Rating(user_id=user_id, book_id=book_id, score=value))
        # Include existing imported aggregate ratings alongside local changes.
        book.average_rating = min(5, max(0, (total + value) / max(book.rating_count, 1)))
        self.repo.session.commit()

    def status(self, user_id, book_id, status):
        reached_level = None
        if status != "" and status not in {value.value for value in ReadingStatus}:
            raise ValueError("Select a reading status.")
        self._book(user_id, book_id)
        if status == ReadingStatus.READ.value:
            from services.progression_service import completion
            reached_level = completion(user_id, book_id)
        entry = self.repo.interaction(ReadingHistory, user_id, book_id)
        if status:
            if entry is None:
                entry = ReadingHistory(user_id=user_id, book_id=book_id)
                self.repo.session.add(entry)
            entry.status = ReadingStatus(status)
            now = datetime.now(UTC)
            if entry.status == ReadingStatus.READING:
                entry.started_at = entry.started_at or now
            elif entry.status == ReadingStatus.WANT_TO_READ:
                entry.started_at = None
            entry.completed_at = (entry.completed_at or now) if entry.status == ReadingStatus.READ else None
        elif entry:
            self.repo.session.delete(entry)
        self.repo.session.commit()
        return reached_level
