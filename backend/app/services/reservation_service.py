"""Concurrency-safe parking reservation service."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.parking_slot import ParkingSlot
from app.models.reservation import Reservation
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.reservation import ReservationCreate, ReservationOut
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification

ACTIVE_RESERVATION_STATUSES = ("pending", "confirmed", "active")


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def sync_reservation_statuses(db: Session) -> list[Reservation]:
    """Promote due reservations to active and mark past-due ones expired."""
    now = datetime.now(timezone.utc)
    expired_list: list[Reservation] = []

    to_activate = (
        db.query(Reservation)
        .filter(
            Reservation.status == "confirmed",
            Reservation.start_time <= now,
            Reservation.end_time > now,
        )
        .all()
    )
    for res in to_activate:
        res.status = "active"

    to_expire = (
        db.query(Reservation)
        .filter(
            Reservation.status.in_(("pending", "confirmed", "active")),
            Reservation.end_time <= now,
        )
        .all()
    )
    for res in to_expire:
        slot = db.get(ParkingSlot, res.slot_id)
        if slot and slot.occupancy_status == "occupied":
            res.status = "completed"
        else:
            res.status = "expired"
            expired_list.append(res)

    if to_activate or to_expire:
        db.commit()

    return expired_list


def serialize_reservation(res: Reservation) -> ReservationOut:
    return ReservationOut(
        id=res.id,
        user_id=res.user_id,
        slot_id=res.slot_id,
        slot_code=res.slot.slot_code if res.slot else None,
        zone=res.slot.zone if res.slot else None,
        vehicle_id=res.vehicle_id,
        vehicle_plate=res.vehicle_plate,
        start_time=_ensure_utc(res.start_time),
        end_time=_ensure_utc(res.end_time),
        status=res.status,
        notes=res.notes,
        created_at=_ensure_utc(res.created_at),
        updated_at=_ensure_utc(res.updated_at),
    )


def create_reservation(
    db: Session,
    *,
    user: User,
    payload: ReservationCreate,
    ip_address: Optional[str] = None,
) -> ReservationOut:
    """Create a slot reservation inside an atomic transaction with row-level slot lock."""
    start_time = _ensure_utc(payload.start_time)
    end_time = start_time + timedelta(minutes=payload.duration_minutes)
    now = datetime.now(timezone.utc)

    if end_time <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reservation end time must be in the future.",
        )

    # Acquire row lock on ParkingSlot to serialize concurrent reservation attempts per slot.
    slot_query = db.query(ParkingSlot).filter(ParkingSlot.id == payload.slot_id)
    if db.bind and db.bind.dialect.name != "sqlite":
        slot_query = slot_query.with_for_update()

    slot = slot_query.first()
    if not slot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking slot not found.")
    if not slot.is_active or slot.occupancy_status == "maintenance":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This parking slot is currently unavailable for reservation.",
        )
    if slot.slot_type == "restricted":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restricted zones cannot be reserved.",
        )

    vehicle_id = payload.vehicle_id
    vehicle_plate = payload.vehicle_plate or ""
    if vehicle_id is not None:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
        if vehicle.user_id != user.id and user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot reserve using another user's vehicle.",
            )
        vehicle_plate = vehicle.license_plate

    # Check overlapping reservations for this slot
    overlap = (
        db.query(Reservation)
        .filter(
            Reservation.slot_id == slot.id,
            Reservation.status.in_(ACTIVE_RESERVATION_STATUSES),
            and_(
                Reservation.start_time < end_time,
                Reservation.end_time > start_time,
            ),
        )
        .first()
    )
    if overlap:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Slot {slot.slot_code} is already reserved between "
                f"{_ensure_utc(overlap.start_time).isoformat()} and {_ensure_utc(overlap.end_time).isoformat()}."
            ),
        )

    initial_status = "active" if start_time <= now < end_time else "confirmed"
    reservation = Reservation(
        user_id=user.id,
        slot_id=slot.id,
        vehicle_id=vehicle_id,
        vehicle_plate=vehicle_plate,
        start_time=start_time,
        end_time=end_time,
        status=initial_status,
        notes=payload.notes,
    )
    db.add(reservation)

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Slot reservation conflict detected by database constraint.",
        ) from exc

    create_notification(
        db,
        user_id=user.id,
        title=f"Reservation Confirmed: {slot.slot_code}",
        message=(
            f"Reserved slot {slot.slot_code} ({slot.zone}) for vehicle {vehicle_plate} "
            f"from {start_time.strftime('%Y-%m-%d %H:%M UTC')} to {end_time.strftime('%H:%M UTC')}."
        ),
        notification_type="reservation",
        related_entity_type="reservation",
        related_entity_id=reservation.id,
    )
    record_audit_log(
        db,
        action="reservation_created",
        resource_type="reservation",
        resource_id=reservation.id,
        user_id=user.id,
        ip_address=ip_address,
        details={"slot_id": slot.id, "slot_code": slot.slot_code, "plate": vehicle_plate},
    )
    db.commit()
    db.refresh(reservation)
    reservation.slot = slot
    return serialize_reservation(reservation)


def cancel_reservation(
    db: Session,
    *,
    reservation_id: int,
    user: User,
    ip_address: Optional[str] = None,
) -> ReservationOut:
    reservation = (
        db.query(Reservation)
        .options(joinedload(Reservation.slot))
        .filter(Reservation.id == reservation_id)
        .first()
    )
    if not reservation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reservation not found.")

    if reservation.user_id != user.id and user.role not in ("admin", "security"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to cancel this reservation.",
        )

    if reservation.status in ("cancelled", "completed", "expired"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel a reservation with status '{reservation.status}'.",
        )

    reservation.status = "cancelled"
    create_notification(
        db,
        user_id=reservation.user_id,
        title=f"Reservation Cancelled: {reservation.slot.slot_code if reservation.slot else reservation.slot_id}",
        message=f"Your reservation #{reservation.id} has been cancelled.",
        notification_type="reservation",
        related_entity_type="reservation",
        related_entity_id=reservation.id,
    )
    record_audit_log(
        db,
        action="reservation_cancelled",
        resource_type="reservation",
        resource_id=reservation.id,
        user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(reservation)
    return serialize_reservation(reservation)


def list_reservations(
    db: Session,
    *,
    user: User,
    slot_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    include_all: bool = False,
) -> list[ReservationOut]:
    sync_reservation_statuses(db)
    query = db.query(Reservation).options(joinedload(Reservation.slot))

    if not include_all or user.role == "user":
        query = query.filter(Reservation.user_id == user.id)
    if slot_id is not None:
        query = query.filter(Reservation.slot_id == slot_id)
    if status_filter:
        query = query.filter(Reservation.status == status_filter)

    rows = query.order_by(Reservation.start_time.desc()).limit(200).all()
    return [serialize_reservation(r) for r in rows]


def get_active_reservation_for_slot(
    db: Session, slot_id: int, at_time: Optional[datetime] = None
) -> Optional[Reservation]:
    ts = _ensure_utc(at_time or datetime.now(timezone.utc))
    return (
        db.query(Reservation)
        .options(joinedload(Reservation.user), joinedload(Reservation.vehicle))
        .filter(
            Reservation.slot_id == slot_id,
            Reservation.status.in_(ACTIVE_RESERVATION_STATUSES),
            Reservation.start_time <= ts,
            Reservation.end_time > ts,
        )
        .order_by(Reservation.start_time.asc())
        .first()
    )
