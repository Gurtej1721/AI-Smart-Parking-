"""Internal AI-to-Backend event ingestion and context sync schemas."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class AIOccupancyEventIn(BaseModel):
    slot_id: int
    video_source_id: Optional[int] = None
    ai_session_id: Optional[int] = None
    new_status: Literal["available", "occupied", "uncertain"]
    vehicle_type: Optional[str] = None
    tracker_id: Optional[int] = None
    confidence: float = Field(ge=0.0, le=1.0)
    is_simulated: bool = False
    snapshot_base64: Optional[str] = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    occurred_at: Optional[datetime] = None


class AIViolationEventIn(BaseModel):
    event_type: Literal[
        "unauthorized_parking",
        "wrong_slot_parking",
        "double_parking",
        "restricted_zone_parking",
        "outside_designated_space",
        "reservation_conflict",
    ]
    severity: Literal["low", "medium", "high", "critical"] = "high"
    slot_id: Optional[int] = None
    reservation_id: Optional[int] = None
    video_source_id: Optional[int] = None
    ai_session_id: Optional[int] = None
    tracker_id: Optional[int] = None
    vehicle_type: Optional[str] = None
    ai_confidence: float = Field(ge=0.0, le=1.0)
    is_simulated: bool = False
    evidence_image_base64: Optional[str] = None
    description: str = Field(min_length=3, max_length=1000)
    dedup_key: str = Field(min_length=3, max_length=128)
    occurred_at: Optional[datetime] = None


class AISessionHeartbeatIn(BaseModel):
    ai_session_id: int
    status: Literal["starting", "running", "stopping", "completed", "failed"] = "running"
    frames_processed: int = Field(ge=0)
    vehicles_detected_total: int = Field(ge=0)
    events_emitted: int = Field(ge=0)
    avg_latency_ms: float = Field(ge=0.0)
    fps_actual: float = Field(ge=0.0)
    error_message: Optional[str] = None
    detected_vehicles_summary: list[dict[str, Any]] = Field(default_factory=list)


class AISlotContext(BaseModel):
    id: int
    slot_code: str
    zone: str
    slot_type: str
    occupancy_status: str
    polygon_coords: list[list[float]]
    has_active_reservation: bool
    active_reservation_id: Optional[int] = None
    expected_vehicle_type: Optional[str] = None
    expected_plate: Optional[str] = None


class AIContextResponse(BaseModel):
    video_source_id: int
    is_simulated: bool
    slots: list[AISlotContext]
    rules: list[dict[str, Any]]
