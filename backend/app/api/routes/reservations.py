"""Parking reservation endpoints with real-time WebSocket updates."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.websocket_manager import ws_manager
from app.database.session import get_db
from app.models.user import User
from app.schemas.reservation import ReservationCreate, ReservationOut
from app.services.reservation_service import (
    cancel_reservation,
    create_reservation,
    list_reservations,
)

router = APIRouter(prefix="/reservations", tags=["Reservations"])


@router.get("", response_model=list[ReservationOut])
def get_reservations(
    slot_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    all_users: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReservationOut]:
    include_all = all_users and current_user.role in ("admin", "security")
    return list_reservations(
        db,
        user=current_user,
        slot_id=slot_id,
        status_filter=status_filter,
        include_all=include_all,
    )


@router.post("", response_model=ReservationOut, status_code=201)
async def book_slot(
    payload: ReservationCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReservationOut:
    ip = request.client.host if request.client else None
    result = create_reservation(db, user=current_user, payload=payload, ip_address=ip)
    await ws_manager.broadcast(
        "reservation_created",
        {
            "id": result.id,
            "slot_id": result.slot_id,
            "slot_code": result.slot_code,
            "start_time": result.start_time.isoformat(),
            "end_time": result.end_time.isoformat(),
            "status": result.status,
        },
    )
    return result


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
async def cancel_booking(
    reservation_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReservationOut:
    ip = request.client.host if request.client else None
    result = cancel_reservation(db, reservation_id=reservation_id, user=current_user, ip_address=ip)
    await ws_manager.broadcast(
        "reservation_cancelled",
        {
            "id": result.id,
            "slot_id": result.slot_id,
            "slot_code": result.slot_code,
            "status": result.status,
        },
    )
    return result
