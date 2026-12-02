"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    APP_NAME: str = "SmartPark AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "smart_parking"
    POSTGRES_USER: str = "smartpark"
    POSTGRES_PASSWORD: str = "smartpark_dev_password"
    DATABASE_URL: str = (
        "postgresql+psycopg2://smartpark:smartpark_dev_password@localhost:5432/smart_parking"
    )

    SECRET_KEY: str = "dev-secret-key-please-change-in-production-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    AI_SERVICE_API_KEY: str = "ai-internal-shared-secret-change-me"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    AI_SERVICE_URL: str = "http://127.0.0.1:8001"

    UPLOAD_DIR: str = str(ROOT_DIR / "backend" / "uploads")
    EVIDENCE_DIR: str = str(ROOT_DIR / "backend" / "evidence")

    MAX_UPLOAD_MB: int = 250
    AUTH_RATE_LIMIT_PER_MINUTE: int = 30

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
