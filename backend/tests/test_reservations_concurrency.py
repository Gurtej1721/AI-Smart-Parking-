"""Reservation lifecycle, overlap prevention, and concurrent booking tests."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from tests.conftest import auth_headers


def test_reservation_creation_overlap_and_cancellation(client):
    driver_hdrs = auth_headers(client, "driver@smartpark.ai", "DriverPass123!")
    admin_hdrs = auth_headers(client, "admin@smartpark.ai", "AdminPass123!")

    slots = client.get("/api/v1/slots", headers=driver_hdrs).json()
    target_slot = next(s for s in slots if s["slot_code"] == "A-01")
    restricted_slot = next(s for s in slots if s["slot_code"] == "R-01")

    start = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()

    # Restricted slot cannot be reserved
    r_restricted = client.post(
        "/api/v1/reservations",
        headers=driver_hdrs,
        json={
            "slot_id": restricted_slot["id"],
            "vehicle_plate": "EV-2026-AR",
            "start_time": start,
            "duration_minutes": 60,
        },
    )
    assert r_restricted.status_code == 403

    # Create valid reservation
    created = client.post(
        "/api/v1/reservations",
        headers=driver_hdrs,
        json={
            "slot_id": target_slot["id"],
            "vehicle_plate": "EV-2026-AR",
            "start_time": start,
            "duration_minutes": 60,
        },
    )
    assert created.status_code == 201, created.text
    res_id = created.json()["id"]

    # Overlapping booking on same slot must be rejected with 409
    overlap = client.post(
        "/api/v1/reservations",
        headers=admin_hdrs,
        json={
            "slot_id": target_slot["id"],
            "vehicle_plate": "OTHER-99",
            "start_time": (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat(),
            "duration_minutes": 45,
        },
    )
    assert overlap.status_code == 409

    # Cancel reservation frees the slot for future bookings
    cancelled = client.post(f"/api/v1/reservations/{res_id}/cancel", headers=driver_hdrs)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    rebook = client.post(
        "/api/v1/reservations",
        headers=admin_hdrs,
        json={
            "slot_id": target_slot["id"],
            "vehicle_plate": "OTHER-99",
            "start_time": start,
            "duration_minutes": 60,
        },
    )
    assert rebook.status_code == 201


def test_concurrent_reservation_race_safety(client, test_engine):
    """Simulate simultaneous booking attempts on the same slot; exactly one must succeed."""
    from fastapi import HTTPException
    from sqlalchemy.orm import sessionmaker

    from app.models.parking_slot import ParkingSlot
    from app.models.user import User
    from app.schemas.reservation import ReservationCreate
    from app.services.reservation_service import create_reservation

    SessionFactory = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    with SessionFactory() as db:
        slot_b1 = db.query(ParkingSlot).filter(ParkingSlot.slot_code == "B-01").first()
        driver = db.query(User).filter(User.email == "driver@smartpark.ai").first()
        admin = db.query(User).filter(User.email == "admin@smartpark.ai").first()
        slot_id = slot_b1.id
        user_ids = [driver.id, admin.id, driver.id, admin.id]

    start = datetime.now(timezone.utc) + timedelta(minutes=1)

    def attempt_book(uid: int, plate: str) -> int:
        with SessionFactory() as thread_db:
            user = thread_db.query(User).filter(User.id == uid).first()
            try:
                create_reservation(
                    thread_db,
                    user=user,
                    payload=ReservationCreate(
                        slot_id=slot_id,
                        vehicle_plate=plate,
                        start_time=start,
                        duration_minutes=60,
                    ),
                )
                return 201
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(attempt_book, uid, f"RACE-0{idx}")
            for idx, uid in enumerate(user_ids, start=1)
        ]
        codes = [f.result() for f in futures]

    assert codes.count(201) == 1
    assert codes.count(409) == 3
