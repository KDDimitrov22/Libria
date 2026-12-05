"""Database model registry.

Import models here so Flask-Migrate discovers every table during autogeneration.
"""

from models.author import Author
from models import progression
from models.api_token import ApiToken
from models.book import Book, book_authors, book_genres
from models.book_recognition_history import BookRecognitionHistory
from models.favorite import Favorite
from models.genre import Genre
from models.ml_model import MLModel
from models.rating import Rating
from models.reading_history import ReadingHistory, ReadingStatus
from models.reader import PreferredAuthor, ReaderSettings, RecentView
from models.recommendation import RecommendationFeedback, RecommendationHistory
from models.user import Role, User
from models.user_genre_preference import UserGenrePreference

__all__ = [
    "ApiToken", "Author", "Book", "BookRecognitionHistory", "Favorite", "Genre", "MLModel",
    "Rating", "ReadingHistory", "ReadingStatus", "RecommendationFeedback",
    "RecommendationHistory", "Role", "User", "UserGenrePreference", "book_authors",
    "book_genres", "PreferredAuthor", "ReaderSettings", "RecentView",
]
