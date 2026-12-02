"""Occupancy event history routes."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.occupancy_event import OccupancyEvent
from app.models.user import User
from app.schemas.occupancy_event import OccupancyEventOut

router = APIRouter(prefix="/occupancy", tags=["Occupancy"])


@router.get("/events", response_model=list[OccupancyEventOut])
def list_occupancy_events(
    slot_id: Optional[int] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OccupancyEventOut]:
    query = db.query(OccupancyEvent).options(joinedload(OccupancyEvent.slot))
    if slot_id is not None:
        query = query.filter(OccupancyEvent.slot_id == slot_id)

    events = query.order_by(OccupancyEvent.occurred_at.desc()).limit(limit).all()
    is_privileged = current_user.role in ("admin", "security")
    return [
        OccupancyEventOut(
            id=ev.id,
            slot_id=ev.slot_id,
            slot_code=ev.slot.slot_code if ev.slot else None,
            video_source_id=ev.video_source_id if is_privileged else None,
            ai_session_id=ev.ai_session_id if is_privileged else None,
            previous_status=ev.previous_status,
            new_status=ev.new_status,
            vehicle_type=ev.vehicle_type,
            tracker_id=ev.tracker_id if is_privileged else None,
            confidence=ev.confidence,
            is_simulated=ev.is_simulated,
            snapshot_path=ev.snapshot_path if is_privileged else None,
            metadata_json=ev.metadata_json if is_privileged else {},
            occurred_at=ev.occurred_at,
        )
        for ev in events
    ]
