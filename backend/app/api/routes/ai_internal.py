"""Internal authenticated endpoints consumed by the AI Computer Vision service."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import verify_ai_service_key
from app.core.websocket_manager import ws_manager
from app.database.session import get_db
from app.models.ai_session import AIProcessingSession
from app.models.parking_rule import ParkingRule
from app.models.parking_slot import ParkingSlot
from app.models.video_source import VideoSource
from app.schemas.ai import (
    AIContextResponse,
    AIOccupancyEventIn,
    AISessionHeartbeatIn,
    AISlotContext,
    AIViolationEventIn,
)
from app.services.occupancy_service import record_occupancy_event
from app.services.reservation_service import (
    get_active_reservation_for_slot,
    sync_reservation_statuses,
)
from app.services.security_service import ingest_violation_event

router = APIRouter(
    prefix="/internal/ai",
    tags=["AI Internal"],
    dependencies=[Depends(verify_ai_service_key)],
)


@router.get("/context/{video_source_id}", response_model=AIContextResponse)
def get_ai_processing_context(
    video_source_id: int,
    db: Session = Depends(get_db),
) -> AIContextResponse:
    """Provide slot polygons, rules, and live reservation status to the AI pipeline."""
    sync_reservation_statuses(db)
    src = db.query(VideoSource).filter(VideoSource.id == video_source_id).first()
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video source not found.")

    slots = db.query(ParkingSlot).filter(ParkingSlot.is_active.is_(True)).all()
    # Match slots assigned to this camera, or unassigned slots if any
    matched_slots = [s for s in slots if s.camera_id in (video_source_id, None)]

    slot_contexts: list[AISlotContext] = []
    for slot in matched_slots:
        active_res = get_active_reservation_for_slot(db, slot.id)
        expected_vtype = None
        if active_res and active_res.vehicle:
            expected_vtype = active_res.vehicle.vehicle_type
        slot_contexts.append(
            AISlotContext(
                id=slot.id,
                slot_code=slot.slot_code,
                zone=slot.zone,
                slot_type=slot.slot_type,
                occupancy_status=slot.occupancy_status,
                polygon_coords=slot.polygon_coords or [],
                has_active_reservation=active_res is not None,
                active_reservation_id=active_res.id if active_res else None,
                expected_vehicle_type=expected_vtype,
                expected_plate=active_res.vehicle_plate if active_res else None,
            )
        )

    rules = db.query(ParkingRule).filter(ParkingRule.is_enabled.is_(True)).all()
    rules_data = [
        {
            "id": r.id,
            "name": r.name,
            "rule_type": r.rule_type,
            "slot_id": r.slot_id,
            "zone": r.zone,
            "min_confidence": r.min_confidence,
            "temporal_threshold_seconds": r.temporal_threshold_seconds,
            "grace_period_minutes": r.grace_period_minutes,
            "severity": r.severity,
            "params_json": r.params_json or {},
        }
        for r in rules
    ]
    return AIContextResponse(
        video_source_id=src.id,
        is_simulated=src.is_simulated,
        slots=slot_contexts,
        rules=rules_data,
    )


@router.post("/occupancy-event")
async def ingest_occupancy_event(
    payload: AIOccupancyEventIn,
    db: Session = Depends(get_db),
) -> dict:
    event_out, slot_out = record_occupancy_event(db, payload)
    await ws_manager.broadcast("slot_occupancy_updated", slot_out.model_dump(mode="json"))
    await ws_manager.broadcast(
        "vehicle_detected",
        {
            "slot_id": slot_out.id,
            "slot_code": slot_out.slot_code,
            "occupancy_status": slot_out.occupancy_status,
            "vehicle_type": event_out.vehicle_type,
            "confidence": event_out.confidence,
            "is_simulated": event_out.is_simulated,
        },
    )
    return {"event": event_out.model_dump(mode="json"), "slot": slot_out.model_dump(mode="json")}


@router.post("/violation-event")
async def ingest_violation(
    payload: AIViolationEventIn,
    db: Session = Depends(get_db),
) -> dict:
    event_out, created_new = ingest_violation_event(db, payload)
    if created_new:
        await ws_manager.broadcast(
            "violation_generated",
            event_out.model_dump(mode="json"),
            roles={"security", "admin"},
        )
        if event_out.slot_id is not None:
            slot = db.query(ParkingSlot).filter(ParkingSlot.id == event_out.slot_id).first()
            if slot:
                active_res = get_active_reservation_for_slot(db, slot.id)
                from app.services.occupancy_service import serialize_slot

                slot_out = serialize_slot(slot, active_res, viewer=None)
                await ws_manager.broadcast(
                    "slot_occupancy_updated", slot_out.model_dump(mode="json")
                )
    return {"event": event_out.model_dump(mode="json"), "created_new": created_new}


@router.post("/heartbeat")
async def ai_session_heartbeat(
    payload: AISessionHeartbeatIn,
    db: Session = Depends(get_db),
) -> dict:
    session = (
        db.query(AIProcessingSession)
        .filter(AIProcessingSession.id == payload.ai_session_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI session not found.")

    now = datetime.now(timezone.utc)
    previous_status = session.status
    session.status = payload.status
    session.frames_processed = payload.frames_processed
    session.vehicles_detected_total = payload.vehicles_detected_total
    session.events_emitted = payload.events_emitted
    session.avg_latency_ms = payload.avg_latency_ms
    session.fps_actual = payload.fps_actual
    session.last_heartbeat_at = now
    if payload.error_message:
        session.error_message = payload.error_message
    if payload.status in ("completed", "failed"):
        session.stopped_at = now

    src = db.query(VideoSource).filter(VideoSource.id == session.video_source_id).first()
    if src:
        src.last_frame_at = now
        if payload.status == "failed":
            src.status = "disconnected" if "disconnect" in (payload.error_message or "").lower() else "error"
            src.last_error = payload.error_message
        elif payload.status == "completed":
            src.status = "stopped"

    db.commit()

    if previous_status != payload.status:
        event_name = (
            "video_source_disconnected"
            if src and src.status == "disconnected"
            else "ai_service_status_changed"
        )
        await ws_manager.broadcast(
            event_name,
            {
                "video_source_id": session.video_source_id,
                "ai_session_id": session.id,
                "status": payload.status,
                "error_message": payload.error_message,
                "is_simulated": session.is_simulated,
            },
        )
    return {"ok": True}
