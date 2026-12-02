"""Security incident lifecycle, deduplication, and resolution service."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.parking_slot import ParkingSlot
from app.models.security_event import SecurityEvent
from app.models.user import User
from app.schemas.ai import AIViolationEventIn
from app.schemas.security_event import SecurityActionRequest, SecurityEventOut, SecurityResolveRequest
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification
from app.services.occupancy_service import _save_base64_image

ACTIVE_SECURITY_STATUSES = ("open", "acknowledged", "investigating")


def serialize_security_event(event: SecurityEvent) -> SecurityEventOut:
    return SecurityEventOut(
        id=event.id,
        event_type=event.event_type,
        severity=event.severity,
        status=event.status,
        slot_id=event.slot_id,
        slot_code=event.slot.slot_code if event.slot else None,
        reservation_id=event.reservation_id,
        video_source_id=event.video_source_id,
        ai_session_id=event.ai_session_id,
        tracker_id=event.tracker_id,
        vehicle_type=event.vehicle_type,
        ai_confidence=event.ai_confidence,
        is_simulated=event.is_simulated,
        evidence_image_url=event.evidence_image_url,
        description=event.description,
        dedup_key=event.dedup_key,
        acknowledged_by=event.acknowledged_by,
        acknowledged_at=event.acknowledged_at,
        resolved_by=event.resolved_by,
        resolved_at=event.resolved_at,
        resolution_notes=event.resolution_notes,
        occurred_at=event.occurred_at,
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


def ingest_violation_event(
    db: Session, payload: AIViolationEventIn
) -> tuple[SecurityEventOut, bool]:
    """Create or deduplicate an incoming AI violation event.

    Returns `(event_out, created_new)` so callers only broadcast fresh alerts.
    """
    now = payload.occurred_at or datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(minutes=2)

    existing = (
        db.query(SecurityEvent)
        .options(joinedload(SecurityEvent.slot))
        .filter(
            SecurityEvent.dedup_key == payload.dedup_key,
            SecurityEvent.status.in_(ACTIVE_SECURITY_STATUSES),
            SecurityEvent.occurred_at >= recent_cutoff,
        )
        .order_by(SecurityEvent.occurred_at.desc())
        .first()
    )
    if existing:
        existing.ai_confidence = max(existing.ai_confidence, payload.ai_confidence)
        existing.occurred_at = now
        db.commit()
        db.refresh(existing)
        return serialize_security_event(existing), False

    evidence_url = _save_base64_image(
        payload.evidence_image_base64,
        subdir="violations",
        prefix=payload.event_type,
    )

    event = SecurityEvent(
        event_type=payload.event_type,
        severity=payload.severity,
        status="open",
        slot_id=payload.slot_id,
        reservation_id=payload.reservation_id,
        video_source_id=payload.video_source_id,
        ai_session_id=payload.ai_session_id,
        tracker_id=payload.tracker_id,
        vehicle_type=payload.vehicle_type,
        ai_confidence=payload.ai_confidence,
        is_simulated=payload.is_simulated,
        evidence_image_url=evidence_url,
        description=payload.description,
        dedup_key=payload.dedup_key,
        occurred_at=now,
    )
    db.add(event)

    slot: Optional[ParkingSlot] = None
    if payload.slot_id is not None:
        slot = db.query(ParkingSlot).filter(ParkingSlot.id == payload.slot_id).first()
        if slot:
            slot.violation_active = True

    db.flush()

    slot_label = slot.slot_code if slot else "Unassigned Area"
    sim_tag = " [SIMULATED]" if payload.is_simulated else ""
    create_notification(
        db,
        target_role="security",
        title=f"Security Alert{sim_tag}: {payload.event_type.replace('_', ' ').title()}",
        message=f"{slot_label}: {payload.description} (Confidence {payload.ai_confidence:.0%})",
        notification_type="violation",
        related_entity_type="security_event",
        related_entity_id=event.id,
    )
    create_notification(
        db,
        target_role="admin",
        title=f"Violation Detected{sim_tag}: {slot_label}",
        message=payload.description,
        notification_type="violation",
        related_entity_type="security_event",
        related_entity_id=event.id,
    )

    db.commit()
    db.refresh(event)
    event.slot = slot
    return serialize_security_event(event), True


def _refresh_slot_violation_flag(db: Session, slot_id: Optional[int]) -> None:
    if slot_id is None:
        return
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == slot_id).first()
    if not slot:
        return
    remaining_open = (
        db.query(SecurityEvent)
        .filter(
            SecurityEvent.slot_id == slot_id,
            SecurityEvent.status.in_(ACTIVE_SECURITY_STATUSES),
        )
        .count()
    )
    slot.violation_active = remaining_open > 0


def acknowledge_security_event(
    db: Session, event_id: int, actor: User, payload: Optional[SecurityActionRequest] = None
) -> SecurityEventOut:
    event = (
        db.query(SecurityEvent)
        .options(joinedload(SecurityEvent.slot))
        .filter(SecurityEvent.id == event_id)
        .first()
    )
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Security event not found.")
    if event.status in ("resolved", "dismissed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot acknowledge an already {event.status} event.",
        )

    event.status = "acknowledged"
    event.acknowledged_by = actor.id
    event.acknowledged_at = datetime.now(timezone.utc)
    if payload and payload.notes:
        event.resolution_notes = payload.notes

    record_audit_log(
        db,
        action="security_event_acknowledged",
        resource_type="security_event",
        resource_id=event.id,
        user_id=actor.id,
        details={"notes": payload.notes if payload else None},
    )
    db.commit()
    db.refresh(event)
    return serialize_security_event(event)


def investigate_security_event(
    db: Session, event_id: int, actor: User, payload: Optional[SecurityActionRequest] = None
) -> SecurityEventOut:
    event = (
        db.query(SecurityEvent)
        .options(joinedload(SecurityEvent.slot))
        .filter(SecurityEvent.id == event_id)
        .first()
    )
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Security event not found.")
    if event.status in ("resolved", "dismissed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot investigate an already {event.status} event.",
        )

    event.status = "investigating"
    if not event.acknowledged_by:
        event.acknowledged_by = actor.id
        event.acknowledged_at = datetime.now(timezone.utc)
    if payload and payload.notes:
        event.resolution_notes = payload.notes

    record_audit_log(
        db,
        action="security_event_investigating",
        resource_type="security_event",
        resource_id=event.id,
        user_id=actor.id,
    )
    db.commit()
    db.refresh(event)
    return serialize_security_event(event)


def resolve_security_event(
    db: Session, event_id: int, actor: User, payload: SecurityResolveRequest
) -> SecurityEventOut:
    event = (
        db.query(SecurityEvent)
        .options(joinedload(SecurityEvent.slot))
        .filter(SecurityEvent.id == event_id)
        .first()
    )
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Security event not found.")

    event.status = payload.status
    event.resolved_by = actor.id
    event.resolved_at = datetime.now(timezone.utc)
    event.resolution_notes = payload.resolution_notes
    db.flush()

    _refresh_slot_violation_flag(db, event.slot_id)
    record_audit_log(
        db,
        action=f"security_event_{payload.status}",
        resource_type="security_event",
        resource_id=event.id,
        user_id=actor.id,
        details={"resolution_notes": payload.resolution_notes},
    )
    db.commit()
    db.refresh(event)
    return serialize_security_event(event)
