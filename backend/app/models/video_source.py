"""VideoSource / Camera ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from .ai_session import AIProcessingSession
    from .occupancy_event import OccupancyEvent
    from .parking_slot import ParkingSlot
    from .security_event import SecurityEvent


class VideoSource(TimestampMixin, Base):
    __tablename__ = "video_sources"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('uploaded_file', 'webcam', 'simulated', 'rtsp_future')",
            name="ck_video_sources_type",
        ),
        CheckConstraint(
            "status IN ('idle', 'running', 'stopped', 'error', 'disconnected')",
            name="ck_video_sources_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="idle", nullable=False, index=True)
    fps_target: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    resolution_width: Mapped[int] = mapped_column(Integer, default=1280, nullable=False)
    resolution_height: Mapped[int] = mapped_column(Integer, default=720, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    last_frame_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    slots: Mapped[List["ParkingSlot"]] = relationship(back_populates="camera")
    sessions: Mapped[List["AIProcessingSession"]] = relationship(
        back_populates="video_source", cascade="all, delete-orphan"
    )
    occupancy_events: Mapped[List["OccupancyEvent"]] = relationship(back_populates="video_source")
    security_events: Mapped[List["SecurityEvent"]] = relationship(back_populates="video_source")
