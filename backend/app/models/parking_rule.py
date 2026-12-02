"""ParkingRule ORM model for configurable violation and grace-period rules."""

from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from .parking_slot import ParkingSlot


class ParkingRule(TimestampMixin, Base):
    __tablename__ = "parking_rules"
    __table_args__ = (
        CheckConstraint(
            "rule_type IN ('unauthorized_parking', 'wrong_slot_parking', 'double_parking', "
            "'restricted_zone_parking', 'outside_designated_space', 'reservation_conflict', 'grace_period')",
            name="ck_parking_rules_type",
        ),
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_parking_rules_severity",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    rule_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    slot_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("parking_slots.id", ondelete="CASCADE"), nullable=True, index=True
    )
    zone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    min_confidence: Mapped[float] = mapped_column(Float, default=0.45, nullable=False)
    temporal_threshold_seconds: Mapped[float] = mapped_column(Float, default=3.0, nullable=False)
    grace_period_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="high", nullable=False)
    params_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    slot: Mapped[Optional["ParkingSlot"]] = relationship(back_populates="rules")
