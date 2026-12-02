"""Vehicle management schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class VehicleCreate(BaseModel):
    license_plate: str = Field(min_length=2, max_length=32)
    make: Optional[str] = Field(default=None, max_length=64)
    model: Optional[str] = Field(default=None, max_length=64)
    color: Optional[str] = Field(default=None, max_length=32)
    vehicle_type: Literal["car", "motorcycle", "bus", "truck"] = "car"
    is_primary: bool = False

    @field_validator("license_plate")
    @classmethod
    def normalize_plate(cls, v: str) -> str:
        cleaned = v.strip().upper().replace(" ", "")
        if len(cleaned) < 2:
            raise ValueError("License plate must have at least 2 characters.")
        return cleaned


class VehicleUpdate(BaseModel):
    make: Optional[str] = Field(default=None, max_length=64)
    model: Optional[str] = Field(default=None, max_length=64)
    color: Optional[str] = Field(default=None, max_length=32)
    vehicle_type: Optional[Literal["car", "motorcycle", "bus", "truck"]] = None
    is_primary: Optional[bool] = None


class VehicleOut(BaseModel):
    id: int
    user_id: int
    license_plate: str
    make: Optional[str] = None
    model: Optional[str] = None
    color: Optional[str] = None
    vehicle_type: str
    is_primary: bool
    created_at: datetime

    model_config = {"from_attributes": True}
