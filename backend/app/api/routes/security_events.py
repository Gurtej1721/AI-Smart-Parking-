"""Security incident review and lifecycle management routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.core.websocket_manager import ws_manager
from app.database.session import get_db
from app.models.security_event import SecurityEvent
from app.models.user import User
from app.schemas.security_event import (
    SecurityActionRequest,
    SecurityEventOut,
    SecurityResolveRequest,
)
from app.services.security_service import (
    acknowledge_security_event,
    investigate_security_event,
    resolve_security_event,
    serialize_security_event,
)

router = APIRouter(prefix="/security-events", tags=["Security Events"])


@router.get("", response_model=list[SecurityEventOut])
def list_security_events(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    event_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    _: User = Depends(require_roles("security", "admin")),
    db: Session = Depends(get_db),
) -> list[SecurityEventOut]:
    query = db.query(SecurityEvent).options(joinedload(SecurityEvent.slot))
    if status_filter:
        query = query.filter(SecurityEvent.status == status_filter)
    if event_type:
        query = query.filter(SecurityEvent.event_type == event_type)

    events = query.order_by(SecurityEvent.occurred_at.desc()).limit(limit).all()
    return [serialize_security_event(ev) for ev in events]


@router.get("/{event_id}", response_model=SecurityEventOut)
def get_security_event(
    event_id: int,
    _: User = Depends(require_roles("security", "admin")),
    db: Session = Depends(get_db),
) -> SecurityEventOut:
    event = (
        db.query(SecurityEvent)
        .options(joinedload(SecurityEvent.slot))
        .filter(SecurityEvent.id == event_id)
        .first()
    )
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Security event not found.")
    return serialize_security_event(event)


@router.post("/{event_id}/acknowledge", response_model=SecurityEventOut)
async def acknowledge_incident(
    event_id: int,
    payload: Optional[SecurityActionRequest] = None,
    actor: User = Depends(require_roles("security", "admin")),
    db: Session = Depends(get_db),
) -> SecurityEventOut:
    result = acknowledge_security_event(db, event_id, actor, payload)
    await ws_manager.broadcast(
        "security_alert_acknowledged",
        result.model_dump(mode="json"),
        roles={"security", "admin"},
    )
    return result


@router.post("/{event_id}/investigate", response_model=SecurityEventOut)
async def investigate_incident(
    event_id: int,
    payload: Optional[SecurityActionRequest] = None,
    actor: User = Depends(require_roles("security", "admin")),
    db: Session = Depends(get_db),
) -> SecurityEventOut:
    result = investigate_security_event(db, event_id, actor, payload)
    await ws_manager.broadcast(
        "security_alert_acknowledged",
        result.model_dump(mode="json"),
        roles={"security", "admin"},
    )
    return result


@router.post("/{event_id}/resolve", response_model=SecurityEventOut)
async def resolve_incident(
    event_id: int,
    payload: SecurityResolveRequest,
    actor: User = Depends(require_roles("security", "admin")),
    db: Session = Depends(get_db),
) -> SecurityEventOut:
    result = resolve_security_event(db, event_id, actor, payload)
    await ws_manager.broadcast(
        "security_alert_resolved",
        result.model_dump(mode="json"),
    )
    return result
