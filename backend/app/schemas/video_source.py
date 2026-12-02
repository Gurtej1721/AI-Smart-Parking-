"""VideoSource schemas with credential-safe public serialization."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class VideoSourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    source_type: Literal["uploaded_file", "webcam", "simulated", "rtsp_future"]
    source_uri: str = Field(min_length=1, max_length=512)
    fps_target: float = Field(default=5.0, ge=0.5, le=30.0)
    resolution_width: int = Field(default=1280, ge=320, le=3840)
    resolution_height: int = Field(default=720, ge=240, le=2160)
    is_simulated: Optional[bool] = None
    config_json: dict[str, Any] = Field(default_factory=dict)


class VideoSourceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    fps_target: Optional[float] = Field(default=None, ge=0.5, le=30.0)
    config_json: Optional[dict[str, Any]] = None


class VideoSourceOut(BaseModel):
    id: int
    name: str
    source_type: str
    source_uri_masked: str
    status: str
    fps_target: float
    resolution_width: int
    resolution_height: int
    is_simulated: bool
    config_json: dict[str, Any]
    last_frame_at: Optional[datetime] = None
    last_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime
