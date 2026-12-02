"""OccupancyEvent ORM model recording AI/sensor occupancy state transitions."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utc_now

if TYPE_CHECKING:
    from .ai_session import AIProcessingSession
    from .parking_slot import ParkingSlot
    from .video_source import VideoSource


class OccupancyEvent(Base):
    __tablename__ = "occupancy_events"
    __table_args__ = (
        CheckConstraint(
            "new_status IN ('available', 'occupied', 'uncertain', 'maintenance')",
            name="ck_occupancy_events_new_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    slot_id: Mapped[int] = mapped_column(
        ForeignKey("parking_slots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    video_source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("video_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ai_session_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ai_processing_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    previous_status: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    new_status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    vehicle_type: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    tracker_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    snapshot_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    slot: Mapped["ParkingSlot"] = relationship(back_populates="occupancy_events")
    video_source: Mapped[Optional["VideoSource"]] = relationship(back_populates="occupancy_events")
    ai_session: Mapped[Optional["AIProcessingSession"]] = relationship(
        back_populates="occupancy_events"
    )
