"""Database-driven parking analytics and metrics aggregation service."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.occupancy_event import OccupancyEvent
from app.models.parking_slot import ParkingSlot
from app.models.reservation import Reservation
from app.models.security_event import SecurityEvent
from app.schemas.analytics import (
    AnalyticsOverview,
    HourlyUtilizationPoint,
    OccupancyTrendPoint,
    ViolationBreakdownPoint,
)
from app.services.occupancy_service import list_slots_with_state


def build_analytics_overview(db: Session) -> AnalyticsOverview:
    slots = list_slots_with_state(db, viewer=None)
    active_slots = [s for s in slots if s.is_active and s.slot_type != "restricted"]
    total_capacity = len(active_slots)

    occupied_count = sum(1 for s in active_slots if s.display_state == "occupied")
    reserved_count = sum(1 for s in active_slots if s.display_state == "reserved")
    available_count = sum(1 for s in active_slots if s.display_state == "available")
    violation_count = sum(1 for s in slots if s.display_state == "violation")
    uncertain_count = sum(1 for s in active_slots if s.display_state == "uncertain")

    occupancy_percentage = (
        round(((occupied_count + reserved_count) / total_capacity) * 100.0, 1)
        if total_capacity > 0
        else 0.0
    )

    reservations = db.query(Reservation).all()
    total_reservations = len(reservations)
    active_reservations = sum(
        1 for r in reservations if r.status in ("pending", "confirmed", "active")
    )

    durations = [
        (r.end_time - r.start_time).total_seconds() / 60.0
        for r in reservations
        if r.status != "cancelled" and r.end_time > r.start_time
    ]
    avg_duration_min = round(sum(durations) / len(durations), 1) if durations else 0.0

    sec_events = db.query(SecurityEvent).all()
    total_violations = len(sec_events)
    open_violations = sum(
        1 for e in sec_events if e.status in ("open", "acknowledged", "investigating")
    )

    violation_counts: dict[str, int] = defaultdict(int)
    for e in sec_events:
        violation_counts[e.event_type] += 1
    violation_breakdown = [
        ViolationBreakdownPoint(event_type=k, count=v)
        for k, v in sorted(violation_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    now = datetime.now(timezone.utc)
    occ_events = (
        db.query(OccupancyEvent)
        .filter(OccupancyEvent.occurred_at >= now - timedelta(days=7))
        .all()
    )

    hourly_occ: dict[int, int] = defaultdict(int)
    hourly_occupied: dict[int, int] = defaultdict(int)
    hourly_res: dict[int, int] = defaultdict(int)

    for ev in occ_events:
        hr = ev.occurred_at.hour
        hourly_occ[hr] += 1
        if ev.new_status == "occupied":
            hourly_occupied[hr] += 1

    for r in reservations:
        if r.status != "cancelled":
            hourly_res[r.start_time.hour] += 1

    hourly_utilization: list[HourlyUtilizationPoint] = []
    peak_hour_label = None
    peak_score = -1
    for hr in range(24):
        label = f"{hr:02d}:00"
        score = hourly_occupied[hr] + hourly_res[hr]
        if score > peak_score and score > 0:
            peak_score = score
            peak_hour_label = label
        hourly_utilization.append(
            HourlyUtilizationPoint(
                hour_label=label,
                occupancy_events=hourly_occ[hr],
                occupied_count=hourly_occupied[hr],
                reservations_count=hourly_res[hr],
            )
        )

    trend_occ: dict[str, int] = defaultdict(int)
    trend_res: dict[str, int] = defaultdict(int)
    trend_vio: dict[str, int] = defaultdict(int)
    for ev in occ_events:
        trend_occ[ev.occurred_at.strftime("%Y-%m-%d")] += 1
    for r in reservations:
        trend_res[r.start_time.strftime("%Y-%m-%d")] += 1
    for se in sec_events:
        trend_vio[se.occurred_at.strftime("%Y-%m-%d")] += 1

    utilization_trends: list[OccupancyTrendPoint] = []
    for day_offset in range(6, -1, -1):
        d = (now - timedelta(days=day_offset)).strftime("%Y-%m-%d")
        utilization_trends.append(
            OccupancyTrendPoint(
                date_label=d,
                occupancy_events=trend_occ[d],
                reservations=trend_res[d],
                violations=trend_vio[d],
            )
        )

    return AnalyticsOverview(
        total_capacity=total_capacity,
        occupied_count=occupied_count,
        reserved_count=reserved_count,
        available_count=available_count,
        violation_count=violation_count,
        uncertain_count=uncertain_count,
        occupancy_percentage=occupancy_percentage,
        total_reservations=total_reservations,
        active_reservations=active_reservations,
        total_violations=total_violations,
        open_violations=open_violations,
        average_parking_duration_minutes=avg_duration_min,
        peak_hour_label=peak_hour_label,
        hourly_utilization=hourly_utilization,
        violation_breakdown=violation_breakdown,
        utilization_trends=utilization_trends,
    )
