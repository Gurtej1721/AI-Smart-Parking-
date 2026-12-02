"""Notification creation and retrieval helpers."""

from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.notification import Notification


def create_notification(
    db: Session,
    *,
    title: str,
    message: str,
    notification_type: str = "system",
    user_id: Optional[int] = None,
    target_role: Optional[str] = None,
    related_entity_type: Optional[str] = None,
    related_entity_id: Optional[int] = None,
) -> Notification:
    note = Notification(
        user_id=user_id,
        target_role=target_role,
        title=title,
        message=message,
        notification_type=notification_type,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
    )
    db.add(note)
    return note


def list_user_notifications(
    db: Session, *, user_id: int, role: str, limit: int = 50
) -> list[Notification]:
    return (
        db.query(Notification)
        .filter(
            or_(
                Notification.user_id == user_id,
                Notification.target_role == role,
                Notification.target_role == "all",
            )
        )
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .all()
    )
