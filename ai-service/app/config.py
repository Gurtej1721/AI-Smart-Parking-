"""AI service configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = Path(__file__).resolve().parents[1]


class AISettings(BaseSettings):
    ENVIRONMENT: str = "development"
    AI_SERVICE_HOST: str = "0.0.0.0"
    AI_SERVICE_PORT: int = 8001
    BACKEND_INTERNAL_URL: str = "http://127.0.0.1:8000"
    AI_SERVICE_API_KEY: str = "ai-internal-shared-secret-change-me"

    YOLO_MODEL_PATH: str = str(AI_SERVICE_DIR / "models" / "yolov8n.pt")
    YOLO_CONFIDENCE_THRESHOLD: float = 0.40
    YOLO_TRACK_LOW_CONFIDENCE: float = 0.15
    OCCUPANCY_IOU_THRESHOLD: float = 0.25
    OCCUPANCY_CONFIRM_FRAMES: int = 3
    DEPARTURE_CONFIRM_FRAMES: int = 4
    VIOLATION_TEMPORAL_SECONDS: float = 3.0
    DETECTION_TARGET_FPS: float = 5.0
    USE_GPU_IF_AVAILABLE: bool = True

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_ai_settings() -> AISettings:
    return AISettings()
