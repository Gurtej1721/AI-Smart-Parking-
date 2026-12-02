"""Reservation creation, verification, and display schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class ReservationCreate(BaseModel):
    slot_id: int
    vehicle_id: Optional[int] = None
    vehicle_plate: Optional[str] = Field(default=None, max_length=32)
    start_time: datetime
    duration_minutes: int = Field(default=60, ge=15, le=1440)
    notes: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def ensure_plate_or_vehicle(self) -> "ReservationCreate":
        if not self.vehicle_id and not (self.vehicle_plate and self.vehicle_plate.strip()):
            raise ValueError("Provide either vehicle_id or vehicle_plate.")
        if self.vehicle_plate:
            self.vehicle_plate = self.vehicle_plate.strip().upper().replace(" ", "")
        return self


class ReservationOut(BaseModel):
    id: int
    user_id: int
    slot_id: int
    slot_code: Optional[str] = None
    zone: Optional[str] = None
    vehicle_id: Optional[int] = None
    vehicle_plate: str
    start_time: datetime
    end_time: datetime
    status: str
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
