"""SecurityEvent ORM model for parking violations and reservation conflicts."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, utc_now

if TYPE_CHECKING:
    from .ai_session import AIProcessingSession
    from .parking_slot import ParkingSlot
    from .reservation import Reservation
    from .user import User
    from .video_source import VideoSource


class SecurityEvent(TimestampMixin, Base):
    __tablename__ = "security_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('unauthorized_parking', 'wrong_slot_parking', 'double_parking', "
            "'restricted_zone_parking', 'outside_designated_space', 'reservation_conflict')",
            name="ck_security_events_type",
        ),
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_security_events_severity",
        ),
        CheckConstraint(
            "status IN ('open', 'acknowledged', 'investigating', 'resolved', 'dismissed')",
            name="ck_security_events_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), default="medium", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False, index=True)

    slot_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("parking_slots.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reservation_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("reservations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    video_source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("video_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ai_session_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ai_processing_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )

    tracker_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    vehicle_type: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    ai_confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_image_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    dedup_key: Mapped[str] = mapped_column(String(128), index=True, nullable=False)

    acknowledged_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )

    slot: Mapped[Optional["ParkingSlot"]] = relationship(back_populates="security_events")
    reservation: Mapped[Optional["Reservation"]] = relationship()
    video_source: Mapped[Optional["VideoSource"]] = relationship(back_populates="security_events")
    ai_session: Mapped[Optional["AIProcessingSession"]] = relationship(
        back_populates="security_events"
    )
    acknowledger: Mapped[Optional["User"]] = relationship(foreign_keys=[acknowledged_by])
    resolver: Mapped[Optional["User"]] = relationship(foreign_keys=[resolved_by])
