"""AIProcessingSession ORM model tracking active/historical AI inference runs."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utc_now

if TYPE_CHECKING:
    from .occupancy_event import OccupancyEvent
    from .security_event import SecurityEvent
    from .video_source import VideoSource


class AIProcessingSession(Base):
    __tablename__ = "ai_processing_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('starting', 'running', 'stopping', 'completed', 'failed')",
            name="ck_ai_sessions_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    video_source_id: Mapped[int] = mapped_column(
        ForeignKey("video_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="starting", nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(64), default="yolov8n.pt", nullable=False)
    device: Mapped[str] = mapped_column(String(24), default="cpu", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    frames_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    vehicles_detected_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    events_emitted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fps_actual: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    stopped_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_heartbeat_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    video_source: Mapped["VideoSource"] = relationship(back_populates="sessions")
    occupancy_events: Mapped[List["OccupancyEvent"]] = relationship(back_populates="ai_session")
    security_events: Mapped[List["SecurityEvent"]] = relationship(back_populates="ai_session")
