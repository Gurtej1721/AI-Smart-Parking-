"""Parking slot ORM model with configurable polygon and 2D layout metadata."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from .occupancy_event import OccupancyEvent
    from .parking_rule import ParkingRule
    from .reservation import Reservation
    from .security_event import SecurityEvent
    from .video_source import VideoSource


class ParkingSlot(TimestampMixin, Base):
    __tablename__ = "parking_slots"
    __table_args__ = (
        CheckConstraint(
            "slot_type IN ('standard', 'ev', 'disabled', 'vip', 'restricted')",
            name="ck_parking_slots_type",
        ),
        CheckConstraint(
            "occupancy_status IN ('available', 'occupied', 'uncertain', 'maintenance')",
            name="ck_parking_slots_occupancy_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    slot_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    zone: Mapped[str] = mapped_column(String(64), default="Zone A", nullable=False, index=True)
    slot_type: Mapped[str] = mapped_column(String(24), default="standard", nullable=False)
    occupancy_status: Mapped[str] = mapped_column(
        String(24), default="available", nullable=False, index=True
    )
    violation_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    polygon_coords: Mapped[list[list[float]]] = mapped_column(JSON, default=list, nullable=False)
    map_rect: Mapped[dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)
    camera_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("video_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_vehicle_type: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    last_tracker_id: Mapped[Optional[int]] = mapped_column(nullable=True)
    last_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    camera: Mapped[Optional["VideoSource"]] = relationship(back_populates="slots")
    reservations: Mapped[List["Reservation"]] = relationship(
        back_populates="slot", cascade="all, delete-orphan"
    )
    occupancy_events: Mapped[List["OccupancyEvent"]] = relationship(
        back_populates="slot", cascade="all, delete-orphan"
    )
    security_events: Mapped[List["SecurityEvent"]] = relationship(back_populates="slot")
    rules: Mapped[List["ParkingRule"]] = relationship(back_populates="slot")
