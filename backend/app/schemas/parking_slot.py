"""Parking slot and interactive 2D layout schemas."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class MapRect(BaseModel):
    x: float = Field(ge=0, le=1000)
    y: float = Field(ge=0, le=1000)
    width: float = Field(gt=0, le=1000)
    height: float = Field(gt=0, le=1000)


class ParkingSlotBase(BaseModel):
    slot_code: str = Field(min_length=1, max_length=32)
    zone: str = Field(default="Zone A", min_length=1, max_length=64)
    slot_type: Literal["standard", "ev", "disabled", "vip", "restricted"] = "standard"
    polygon_coords: list[list[float]] = Field(default_factory=list)
    map_rect: dict[str, float] = Field(default_factory=dict)
    camera_id: Optional[int] = None
    is_active: bool = True

    @field_validator("polygon_coords")
    @classmethod
    def validate_polygon(cls, coords: list[list[float]]) -> list[list[float]]:
        if coords and len(coords) < 3:
            raise ValueError("Polygon coordinates must contain at least 3 [x, y] points.")
        for pt in coords:
            if len(pt) != 2:
                raise ValueError("Each polygon vertex must be a [x, y] pair.")
        return coords


class ParkingSlotCreate(ParkingSlotBase):
    occupancy_status: Literal["available", "occupied", "uncertain", "maintenance"] = "available"


class ParkingSlotUpdate(BaseModel):
    zone: Optional[str] = Field(default=None, min_length=1, max_length=64)
    slot_type: Optional[Literal["standard", "ev", "disabled", "vip", "restricted"]] = None
    occupancy_status: Optional[Literal["available", "occupied", "uncertain", "maintenance"]] = None
    violation_active: Optional[bool] = None
    polygon_coords: Optional[list[list[float]]] = None
    map_rect: Optional[dict[str, float]] = None
    camera_id: Optional[int] = None
    is_active: Optional[bool] = None


class ActiveReservationBadge(BaseModel):
    id: int
    start_time: datetime
    end_time: datetime
    status: str
    is_mine: bool
    vehicle_plate: Optional[str] = None
    user_name: Optional[str] = None


class ParkingSlotOut(BaseModel):
    id: int
    slot_code: str
    zone: str
    slot_type: str
    occupancy_status: str
    display_state: Literal["available", "occupied", "reserved", "violation", "uncertain"]
    violation_active: bool
    polygon_coords: list[list[float]]
    map_rect: dict[str, Any]
    camera_id: Optional[int] = None
    is_active: bool
    last_vehicle_type: Optional[str] = None
    last_tracker_id: Optional[int] = None
    last_confidence: Optional[float] = None
    last_is_simulated: bool
    last_updated_at: Optional[datetime] = None
    active_reservation: Optional[ActiveReservationBadge] = None
    authorized_vehicle_info: Optional[str] = None

    model_config = {"from_attributes": True}
