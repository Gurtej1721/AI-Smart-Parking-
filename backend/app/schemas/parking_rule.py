"""ParkingRule configuration schemas."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ParkingRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    rule_type: Literal[
        "unauthorized_parking",
        "wrong_slot_parking",
        "double_parking",
        "restricted_zone_parking",
        "outside_designated_space",
        "reservation_conflict",
        "grace_period",
    ]
    slot_id: Optional[int] = None
    zone: Optional[str] = Field(default=None, max_length=64)
    is_enabled: bool = True
    min_confidence: float = Field(default=0.45, ge=0.1, le=0.99)
    temporal_threshold_seconds: float = Field(default=3.0, ge=0.5, le=120.0)
    grace_period_minutes: int = Field(default=15, ge=0, le=120)
    severity: Literal["low", "medium", "high", "critical"] = "high"
    params_json: dict[str, Any] = Field(default_factory=dict)


class ParkingRuleUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    min_confidence: Optional[float] = Field(default=None, ge=0.1, le=0.99)
    temporal_threshold_seconds: Optional[float] = Field(default=None, ge=0.5, le=120.0)
    grace_period_minutes: Optional[int] = Field(default=None, ge=0, le=120)
    severity: Optional[Literal["low", "medium", "high", "critical"]] = None
    params_json: Optional[dict[str, Any]] = None


class ParkingRuleOut(BaseModel):
    id: int
    name: str
    rule_type: str
    slot_id: Optional[int] = None
    zone: Optional[str] = None
    is_enabled: bool
    min_confidence: float
    temporal_threshold_seconds: float
    grace_period_minutes: int
    severity: str
    params_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
