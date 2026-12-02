"""Parking slot discovery and admin layout/polygon configuration routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.websocket_manager import ws_manager
from app.database.session import get_db
from app.models.parking_slot import ParkingSlot
from app.models.user import User
from app.schemas.parking_slot import ParkingSlotCreate, ParkingSlotOut, ParkingSlotUpdate
from app.services.audit_service import record_audit_log
from app.services.occupancy_service import list_slots_with_state, serialize_slot
from app.services.reservation_service import get_active_reservation_for_slot

router = APIRouter(prefix="/slots", tags=["Parking Slots"])


@router.get("", response_model=list[ParkingSlotOut])
def list_slots(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ParkingSlotOut]:
    return list_slots_with_state(db, viewer=current_user)


@router.get("/{slot_id}", response_model=ParkingSlotOut)
def get_slot(
    slot_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ParkingSlotOut:
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking slot not found.")
    active_res = get_active_reservation_for_slot(db, slot.id)
    return serialize_slot(slot, active_res, viewer=current_user)


@router.post("", response_model=ParkingSlotOut, status_code=201)
async def create_slot(
    payload: ParkingSlotCreate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ParkingSlotOut:
    code = payload.slot_code.strip().upper()
    if db.query(ParkingSlot).filter(ParkingSlot.slot_code == code).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Parking slot '{code}' already exists.",
        )

    slot = ParkingSlot(
        slot_code=code,
        zone=payload.zone.strip(),
        slot_type=payload.slot_type,
        occupancy_status=payload.occupancy_status,
        polygon_coords=payload.polygon_coords,
        map_rect=payload.map_rect,
        camera_id=payload.camera_id,
        is_active=payload.is_active,
    )
    db.add(slot)
    db.flush()
    record_audit_log(
        db,
        action="slot_created",
        resource_type="parking_slot",
        resource_id=slot.id,
        user_id=admin.id,
        details={"slot_code": slot.slot_code, "zone": slot.zone},
    )
    db.commit()
    db.refresh(slot)

    out = serialize_slot(slot, None, viewer=admin)
    await ws_manager.broadcast("slot_occupancy_updated", out.model_dump(mode="json"))
    return out


@router.patch("/{slot_id}", response_model=ParkingSlotOut)
async def update_slot(
    slot_id: int,
    payload: ParkingSlotUpdate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ParkingSlotOut:
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking slot not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(slot, field, value)

    record_audit_log(
        db,
        action="slot_updated",
        resource_type="parking_slot",
        resource_id=slot.id,
        user_id=admin.id,
        details=updates,
    )
    db.commit()
    db.refresh(slot)

    active_res = get_active_reservation_for_slot(db, slot.id)
    out = serialize_slot(slot, active_res, viewer=admin)
    await ws_manager.broadcast("slot_occupancy_updated", out.model_dump(mode="json"))
    return out


@router.delete("/{slot_id}", status_code=204)
async def delete_slot(
    slot_id: int,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> None:
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking slot not found.")
    record_audit_log(
        db,
        action="slot_deleted",
        resource_type="parking_slot",
        resource_id=slot.id,
        user_id=admin.id,
        details={"slot_code": slot.slot_code},
    )
    db.delete(slot)
    db.commit()
