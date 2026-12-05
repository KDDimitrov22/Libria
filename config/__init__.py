"""Environment-aware configuration for Libria."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class Config:
    """Shared configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,
    }
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
    READING_REWARDS = {key: int(os.getenv(f"LIBRIA_XP_{key.upper()}", default))
                       for key, default in {"completion":100, "pages":10, "review":20,
                                            "week":50, "challenge":150, "streak":50}.items()}
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", str(10 * 1024 * 1024)))

    @classmethod
    def validate(cls) -> None:
        """Fail early when production-safe settings have not been supplied."""
        if any(not 0 <= amount <= 10000 for amount in cls.READING_REWARDS.values()):
            raise RuntimeError("Reading rewards must be between 0 and 10000 XP.")
        if not cls.SECRET_KEY:
            raise RuntimeError("SECRET_KEY must be configured.")
        if not cls.SQLALCHEMY_DATABASE_URI:
            raise RuntimeError("DATABASE_URL must be configured.")


class DevelopmentConfig(Config):
    """Local development settings."""

    DEBUG = True


class TestingConfig(Config):
    """Isolated test settings; tests normally override the database URI."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "test-only-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite://"


class ProductionConfig(Config):
    """Production settings."""

    DEBUG = False


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
