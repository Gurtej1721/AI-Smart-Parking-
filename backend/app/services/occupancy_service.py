"""Slot occupancy, display state computation, and AI occupancy ingestion service."""

import base64
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.occupancy_event import OccupancyEvent
from app.models.parking_slot import ParkingSlot
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.ai import AIOccupancyEventIn
from app.schemas.occupancy_event import OccupancyEventOut
from app.schemas.parking_slot import ActiveReservationBadge, ParkingSlotOut
from app.services.reservation_service import (
    get_active_reservation_for_slot,
    sync_reservation_statuses,
)


def compute_display_state(
    slot: ParkingSlot, active_reservation: Optional[Reservation]
) -> str:
    """Compute canonical 2D map visual state without mutating raw occupancy."""
    if slot.violation_active:
        return "violation"
    if not slot.is_active or slot.occupancy_status in ("uncertain", "maintenance"):
        return "uncertain"
    if slot.occupancy_status == "occupied":
        return "occupied"
    if active_reservation is not None:
        return "reserved"
    return "available"


def serialize_slot(
    slot: ParkingSlot,
    active_reservation: Optional[Reservation],
    viewer: Optional[User] = None,
) -> ParkingSlotOut:
    badge: Optional[ActiveReservationBadge] = None
    authorized_info: Optional[str] = None

    if active_reservation is not None:
        is_mine = viewer is not None and active_reservation.user_id == viewer.id
        can_see_private = viewer is not None and (
            viewer.role in ("admin", "security") or is_mine
        )
        plate = active_reservation.vehicle_plate if can_see_private else None
        holder_name = (
            active_reservation.user.full_name
            if (can_see_private and active_reservation.user)
            else None
        )
        badge = ActiveReservationBadge(
            id=active_reservation.id,
            start_time=active_reservation.start_time,
            end_time=active_reservation.end_time,
            status=active_reservation.status,
            is_mine=is_mine,
            vehicle_plate=plate,
            user_name=holder_name,
        )
        if can_see_private:
            authorized_info = f"Authorized: {active_reservation.vehicle_plate}"
        else:
            authorized_info = "Reserved"

    return ParkingSlotOut(
        id=slot.id,
        slot_code=slot.slot_code,
        zone=slot.zone,
        slot_type=slot.slot_type,
        occupancy_status=slot.occupancy_status,
        display_state=compute_display_state(slot, active_reservation),  # type: ignore[arg-type]
        violation_active=slot.violation_active,
        polygon_coords=slot.polygon_coords or [],
        map_rect=slot.map_rect or {},
        camera_id=slot.camera_id,
        is_active=slot.is_active,
        last_vehicle_type=slot.last_vehicle_type,
        last_tracker_id=slot.last_tracker_id,
        last_confidence=slot.last_confidence,
        last_is_simulated=slot.last_is_simulated,
        last_updated_at=slot.last_updated_at,
        active_reservation=badge,
        authorized_vehicle_info=authorized_info,
    )


def list_slots_with_state(db: Session, viewer: Optional[User] = None) -> list[ParkingSlotOut]:
    sync_reservation_statuses(db)
    slots = db.query(ParkingSlot).order_by(ParkingSlot.slot_code.asc()).all()
    results: list[ParkingSlotOut] = []
    for slot in slots:
        active_res = get_active_reservation_for_slot(db, slot.id)
        results.append(serialize_slot(slot, active_res, viewer=viewer))
    return results


def _save_base64_image(data_b64: Optional[str], subdir: str, prefix: str) -> Optional[str]:
    if not data_b64:
        return None
    raw = data_b64.split(",", 1)[-1]
    try:
        img_bytes = base64.b64decode(raw, validate=True)
    except Exception:
        return None
    settings = get_settings()
    target_dir = Path(settings.EVIDENCE_DIR) / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{prefix}_{uuid4().hex[:12]}.jpg"
    file_path = target_dir / filename
    file_path.write_bytes(img_bytes)
    return f"/media/evidence/{subdir}/{filename}"


def record_occupancy_event(
    db: Session, payload: AIOccupancyEventIn
) -> tuple[OccupancyEventOut, ParkingSlotOut]:
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == payload.slot_id).first()
    if not slot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking slot not found.")

    occurred_at = payload.occurred_at or datetime.now(timezone.utc)
    previous_status = slot.occupancy_status
    snapshot_url = _save_base64_image(
        payload.snapshot_base64, subdir="snapshots", prefix=f"slot_{slot.slot_code}"
    )

    event = OccupancyEvent(
        slot_id=slot.id,
        video_source_id=payload.video_source_id,
        ai_session_id=payload.ai_session_id,
        previous_status=previous_status,
        new_status=payload.new_status,
        vehicle_type=payload.vehicle_type,
        tracker_id=payload.tracker_id,
        confidence=payload.confidence,
        is_simulated=payload.is_simulated,
        snapshot_path=snapshot_url,
        metadata_json=payload.metadata_json,
        occurred_at=occurred_at,
    )
    db.add(event)

    slot.occupancy_status = payload.new_status
    slot.last_vehicle_type = payload.vehicle_type if payload.new_status != "available" else None
    slot.last_tracker_id = payload.tracker_id if payload.new_status != "available" else None
    slot.last_confidence = payload.confidence
    slot.last_is_simulated = payload.is_simulated
    slot.last_updated_at = occurred_at

    db.commit()
    db.refresh(event)
    db.refresh(slot)

    active_res = get_active_reservation_for_slot(db, slot.id)
    slot_out = serialize_slot(slot, active_res, viewer=None)
    event_out = OccupancyEventOut(
        id=event.id,
        slot_id=event.slot_id,
        slot_code=slot.slot_code,
        video_source_id=event.video_source_id,
        ai_session_id=event.ai_session_id,
        previous_status=event.previous_status,
        new_status=event.new_status,
        vehicle_type=event.vehicle_type,
        tracker_id=event.tracker_id,
        confidence=event.confidence,
        is_simulated=event.is_simulated,
        snapshot_path=event.snapshot_path,
        metadata_json=event.metadata_json,
        occurred_at=event.occurred_at,
    )
    return event_out, slot_out
