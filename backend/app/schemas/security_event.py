"""SecurityEvent incident review and lifecycle schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class SecurityEventOut(BaseModel):
    id: int
    event_type: str
    severity: str
    status: str
    slot_id: Optional[int] = None
    slot_code: Optional[str] = None
    reservation_id: Optional[int] = None
    video_source_id: Optional[int] = None
    ai_session_id: Optional[int] = None
    tracker_id: Optional[int] = None
    vehicle_type: Optional[str] = None
    ai_confidence: float
    is_simulated: bool
    evidence_image_url: Optional[str] = None
    description: str
    dedup_key: str
    acknowledged_by: Optional[int] = None
    acknowledged_at: Optional[datetime] = None
    resolved_by: Optional[int] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    occurred_at: datetime
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SecurityActionRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=1000)


class SecurityResolveRequest(BaseModel):
    status: Literal["resolved", "dismissed"] = "resolved"
    resolution_notes: str = Field(min_length=3, max_length=1000)
