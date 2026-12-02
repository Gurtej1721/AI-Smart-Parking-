"""Idempotent database seed helper for initial users, slots, rules, and demo video source."""

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.parking_rule import ParkingRule
from app.models.parking_slot import ParkingSlot
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.video_source import VideoSource


DEFAULT_SLOTS = [
    ("A-01", "Zone A", "standard", [[0.05, 0.12], [0.21, 0.12], [0.21, 0.36], [0.05, 0.36]], {"x": 50, "y": 50, "width": 160, "height": 145}),
    ("A-02", "Zone A", "standard", [[0.23, 0.12], [0.39, 0.12], [0.39, 0.36], [0.23, 0.36]], {"x": 230, "y": 50, "width": 160, "height": 145}),
    ("A-03", "Zone A", "ev",       [[0.41, 0.12], [0.57, 0.12], [0.57, 0.36], [0.41, 0.36]], {"x": 410, "y": 50, "width": 160, "height": 145}),
    ("A-04", "Zone A", "ev",       [[0.59, 0.12], [0.75, 0.12], [0.75, 0.36], [0.59, 0.36]], {"x": 590, "y": 50, "width": 160, "height": 145}),
    ("A-05", "Zone A", "disabled", [[0.77, 0.12], [0.93, 0.12], [0.93, 0.36], [0.77, 0.36]], {"x": 770, "y": 50, "width": 160, "height": 145}),
    ("B-01", "Zone B", "standard", [[0.05, 0.62], [0.21, 0.62], [0.21, 0.88], [0.05, 0.88]], {"x": 50, "y": 335, "width": 160, "height": 145}),
    ("B-02", "Zone B", "standard", [[0.23, 0.62], [0.39, 0.62], [0.39, 0.88], [0.23, 0.88]], {"x": 230, "y": 335, "width": 160, "height": 145}),
    ("B-03", "Zone B", "vip",      [[0.41, 0.62], [0.57, 0.62], [0.57, 0.88], [0.41, 0.88]], {"x": 410, "y": 335, "width": 160, "height": 145}),
    ("B-04", "Zone B", "vip",      [[0.59, 0.62], [0.75, 0.62], [0.75, 0.88], [0.59, 0.88]], {"x": 590, "y": 335, "width": 160, "height": 145}),
    ("R-01", "Restricted", "restricted", [[0.77, 0.62], [0.93, 0.62], [0.93, 0.88], [0.77, 0.88]], {"x": 770, "y": 335, "width": 160, "height": 145}),
]

DEFAULT_RULES = [
    ("Restricted Zone No-Parking", "restricted_zone_parking", "critical", 0.40, 2.5, 0, {"description": "Alert whenever any vehicle remains inside a restricted/fire-lane polygon."}),
    ("Reserved Slot Conflict", "reservation_conflict", "high", 0.45, 3.0, 15, {"description": "Alert when a slot under active reservation is unexpectedly occupied or mismatched."}),
    ("VIP / Permit Unauthorized Parking", "unauthorized_parking", "high", 0.45, 3.5, 10, {"description": "Alert when VIP/disabled/EV slots are occupied without an active authorization."}),
    ("Wrong-Slot Parking", "wrong_slot_parking", "medium", 0.45, 3.0, 10, {"description": "Alert when a vehicle straddles slot boundaries or parks outside its designated bay."}),
    ("Double Parking Aisle Block", "double_parking", "high", 0.45, 3.0, 0, {"description": "Alert when a stationary vehicle blocks the driving aisle adjacent to an occupied slot."}),
    ("Outside Designated Space", "outside_designated_space", "medium", 0.45, 4.0, 0, {"description": "Alert when a vehicle remains stationary outside all configured slot polygons."}),
]


def seed_initial_data(db: Session) -> None:
    """Populate initial demo users, slots, rules, and simulated video source if missing."""
    demo_users = [
        ("admin@smartpark.ai", "System Administrator", "AdminPass123!", "admin", "+1-555-0100"),
        ("security@smartpark.ai", "Chief Security Officer", "SecurityPass123!", "security", "+1-555-0101"),
        ("driver@smartpark.ai", "Alex Rivera", "DriverPass123!", "user", "+1-555-0102"),
    ]
    user_map: dict[str, User] = {}
    for email, full_name, password, role, phone in demo_users:
        existing = db.query(User).filter(User.email == email).first()
        if not existing:
            existing = User(
                email=email,
                full_name=full_name,
                hashed_password=hash_password(password),
                role=role,
                phone=phone,
                is_active=True,
            )
            db.add(existing)
            db.flush()
        user_map[email] = existing

    driver = user_map["driver@smartpark.ai"]
    if not db.query(Vehicle).filter(Vehicle.user_id == driver.id).first():
        db.add(
            Vehicle(
                user_id=driver.id,
                license_plate="EV-2026-AR",
                make="Tesla",
                model="Model 3",
                color="Midnight Silver",
                vehicle_type="car",
                is_primary=True,
            )
        )

    sim_source = db.query(VideoSource).filter(VideoSource.name == "Simulated Lot Camera (Test Mode)").first()
    if not sim_source:
        sim_source = VideoSource(
            name="Simulated Lot Camera (Test Mode)",
            source_type="simulated",
            source_uri="sim://lot-alpha-default",
            status="idle",
            fps_target=5.0,
            resolution_width=1280,
            resolution_height=720,
            is_simulated=True,
            config_json={
                "scenario": "mixed_occupancy_and_violations",
                "note": "Clearly flagged synthetic video simulator for testing without live cameras.",
            },
        )
        db.add(sim_source)
        db.flush()

    for code, zone, slot_type, poly, rect in DEFAULT_SLOTS:
        if not db.query(ParkingSlot).filter(ParkingSlot.slot_code == code).first():
            db.add(
                ParkingSlot(
                    slot_code=code,
                    zone=zone,
                    slot_type=slot_type,
                    occupancy_status="available",
                    polygon_coords=poly,
                    map_rect=rect,
                    camera_id=sim_source.id,
                    is_active=True,
                )
            )

    for name, rule_type, severity, min_conf, temp_s, grace_m, params in DEFAULT_RULES:
        if not db.query(ParkingRule).filter(ParkingRule.name == name).first():
            db.add(
                ParkingRule(
                    name=name,
                    rule_type=rule_type,
                    severity=severity,
                    min_confidence=min_conf,
                    temporal_threshold_seconds=temp_s,
                    grace_period_minutes=grace_m,
                    is_enabled=True,
                    params_json=params,
                )
            )

    db.commit()
