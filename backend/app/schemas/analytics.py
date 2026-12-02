"""Analytics and system health summary schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class HourlyUtilizationPoint(BaseModel):
    hour_label: str
    occupancy_events: int
    occupied_count: int
    reservations_count: int


class ViolationBreakdownPoint(BaseModel):
    event_type: str
    count: int


class OccupancyTrendPoint(BaseModel):
    date_label: str
    occupancy_events: int
    reservations: int
    violations: int


class AnalyticsOverview(BaseModel):
    total_capacity: int
    occupied_count: int
    reserved_count: int
    available_count: int
    violation_count: int
    uncertain_count: int
    occupancy_percentage: float
    total_reservations: int
    active_reservations: int
    total_violations: int
    open_violations: int
    average_parking_duration_minutes: float
    peak_hour_label: Optional[str] = None
    hourly_utilization: list[HourlyUtilizationPoint]
    violation_breakdown: list[ViolationBreakdownPoint]
    utilization_trends: list[OccupancyTrendPoint]


class AISessionOut(BaseModel):
    id: int
    video_source_id: int
    status: str
    model_name: str
    device: str
    is_simulated: bool
    frames_processed: int
    vehicles_detected_total: int
    events_emitted: int
    avg_latency_ms: float
    fps_actual: float
    started_at: datetime
    stopped_at: Optional[datetime] = None
    last_heartbeat_at: datetime
    error_message: Optional[str] = None

    model_config = {"from_attributes": True}
