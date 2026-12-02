"""OccupancyEvent schemas."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class OccupancyEventOut(BaseModel):
    id: int
    slot_id: int
    slot_code: Optional[str] = None
    video_source_id: Optional[int] = None
    ai_session_id: Optional[int] = None
    previous_status: Optional[str] = None
    new_status: str
    vehicle_type: Optional[str] = None
    tracker_id: Optional[int] = None
    confidence: float
    is_simulated: bool
    snapshot_path: Optional[str] = None
    metadata_json: dict[str, Any]
    occurred_at: datetime

    model_config = {"from_attributes": True}
