"""Full-stack end-to-end integration test across PostgreSQL, Backend, AI Service, and WebSockets."""

import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
import websockets

ROOT_DIR = Path(__file__).resolve().parents[2]
PYTHON_EXE = sys.executable
TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://smartpark:smartpark_dev_password@localhost:5432/smart_parking_test",
)


def _wait_for_http(url: str, timeout: float = 20.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = httpx.get(url, timeout=1.5)
            if r.status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.4)
    raise TimeoutError(f"Service at {url} did not become healthy within {timeout}s")


@pytest.mark.asyncio
async def test_full_end_to_end_ai_backend_db_websocket_workflow():
    backend_port = 18000
    ai_port = 18001
    backend_url = f"http://127.0.0.1:{backend_port}"
    ai_url = f"http://127.0.0.1:{ai_port}"

    env = os.environ.copy()
    env["DATABASE_URL"] = TEST_DB_URL
    env["ENVIRONMENT"] = "development"
    env["AI_SERVICE_URL"] = ai_url
    env["BACKEND_INTERNAL_URL"] = backend_url
    env["AI_SERVICE_API_KEY"] = "e2e-shared-test-key"
    env["SECRET_KEY"] = "e2e-jwt-secret-key-at-least-32-chars-long"
    env["UPLOAD_DIR"] = str(ROOT_DIR / "backend" / "uploads")
    env["EVIDENCE_DIR"] = str(ROOT_DIR / "backend" / "evidence")

    # Reset and seed test database cleanly before starting processes
    sys.path.insert(0, str(ROOT_DIR / "backend"))
    from app.database.base import Base  # noqa: E402
    from app.database.seed import seed_initial_data  # noqa: E402
    from app.database.session import build_engine  # noqa: E402
    from sqlalchemy.orm import sessionmaker  # noqa: E402
    import app.models  # noqa: F401, E402

    eng = build_engine(TEST_DB_URL)
    Base.metadata.drop_all(bind=eng)
    Base.metadata.create_all(bind=eng)
    with sessionmaker(bind=eng, expire_on_commit=False)() as db:
        seed_initial_data(db)
    eng.dispose()

    backend_proc = subprocess.Popen(
        [
            PYTHON_EXE,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(backend_port),
        ],
        cwd=str(ROOT_DIR / "backend"),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    ai_proc = subprocess.Popen(
        [
            PYTHON_EXE,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(ai_port),
        ],
        cwd=str(ROOT_DIR / "ai-service"),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        _wait_for_http(f"{backend_url}/api/v1/health", timeout=25.0)
        _wait_for_http(f"{ai_url}/health", timeout=25.0)

        async with httpx.AsyncClient(base_url=f"{backend_url}/api/v1", timeout=10.0) as client:
            # 1. Register new driver and log in admin & security
            reg = await client.post(
                "/auth/register",
                json={
                    "email": "e2edriver@smartpark.ai",
                    "full_name": "E2E Driver",
                    "password": "E2EPassword123!",
                },
            )
            assert reg.status_code == 201
            driver_token = reg.json()["access_token"]

            admin_login = await client.post(
                "/auth/login",
                json={"email": "admin@smartpark.ai", "password": "AdminPass123!"},
            )
            assert admin_login.status_code == 200
            admin_token = admin_login.json()["access_token"]

            sec_login = await client.post(
                "/auth/login",
                json={"email": "security@smartpark.ai", "password": "SecurityPass123!"},
            )
            assert sec_login.status_code == 200
            sec_token = sec_login.json()["access_token"]

            driver_hdrs = {"Authorization": f"Bearer {driver_token}"}
            admin_hdrs = {"Authorization": f"Bearer {admin_token}"}
            sec_hdrs = {"Authorization": f"Bearer {sec_token}"}

            # 2. Check health shows AI service healthy and DB connected
            health = (await client.get("/health")).json()
            assert health["database"]["connected"] is True
            assert health["ai_service"]["status"] == "healthy"

            # 3. Driver views available slots and reserves B-01
            slots = (await client.get("/slots", headers=driver_hdrs)).json()
            slot_b1 = next(s for s in slots if s["slot_code"] == "B-01")
            book = await client.post(
                "/reservations",
                headers=driver_hdrs,
                json={
                    "slot_id": slot_b1["id"],
                    "vehicle_plate": "E2E-2026",
                    "start_time": (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat(),
                    "duration_minutes": 60,
                },
            )
            assert book.status_code == 201

            # 4. Admin lists video sources and starts AI processing on Simulated Lot Camera (id=1)
            sources = (await client.get("/video-sources", headers=admin_hdrs)).json()
            sim_src = next(s for s in sources if s["source_type"] == "simulated")

            ws_url = f"ws://127.0.0.1:{backend_port}/ws/live?token={sec_token}"
            received_events: list[dict] = []

            async with websockets.connect(ws_url) as ws:
                hello = await ws.recv()
                assert "connected" in hello

                start_resp = await client.post(
                    f"/video-sources/{sim_src['id']}/start", headers=admin_hdrs
                )
                assert start_resp.status_code == 200, start_resp.text

                # Wait up to 14s for AI pipeline to process frames, confirm occupancy + violations, and broadcast via WS
                deadline = time.monotonic() + 14.0
                got_occ = False
                got_vio = False
                while time.monotonic() < deadline and not (got_occ and got_vio):
                    try:
                        raw_msg = await asyncio_recv(ws, timeout=1.5)
                        import json

                        parsed = json.loads(raw_msg)
                        received_events.append(parsed)
                        if parsed.get("event") == "slot_occupancy_updated":
                            got_occ = True
                        if parsed.get("event") == "violation_generated":
                            got_vio = True
                    except TimeoutError:
                        pass

                assert got_occ, f"Expected slot_occupancy_updated WS event, got: {received_events}"
                assert got_vio, f"Expected violation_generated WS event, got: {received_events}"

            # 5. Verify annotated JPEG frame is served through authenticated backend proxy
            frame_resp = await client.get(
                f"/video-sources/{sim_src['id']}/annotated-frame",
                headers=admin_hdrs,
            )
            assert frame_resp.status_code == 200
            assert frame_resp.content[:2] == b"\xff\xd8"

            # 6. Verify security incidents persisted in PostgreSQL with evidence image, then resolve them
            incidents = (await client.get("/security-events", headers=sec_hdrs)).json()
            assert len(incidents) >= 1
            inc = incidents[0]
            assert inc["is_simulated"] is True
            assert inc["evidence_image_url"]

            # Fetch evidence image via backend static mount
            ev_img = await httpx.AsyncClient().get(f"{backend_url}{inc['evidence_image_url']}")
            assert ev_img.status_code == 200
            assert ev_img.content[:2] == b"\xff\xd8"

            ack = await client.post(
                f"/security-events/{inc['id']}/acknowledge", headers=sec_hdrs
            )
            assert ack.status_code == 200
            res = await client.post(
                f"/security-events/{inc['id']}/resolve",
                headers=sec_hdrs,
                json={"status": "resolved", "resolution_notes": "E2E integration verified."},
            )
            assert res.status_code == 200
            assert res.json()["status"] == "resolved"

            # 7. Verify uploaded video file endpoint works cleanly too
            sample_mp4 = ROOT_DIR / "scripts" / "sample_parking_lot.mp4"
            if sample_mp4.exists():
                with sample_mp4.open("rb") as f:
                    up = await client.post(
                        "/video-sources/upload?name=E2E-Uploaded-Lot&fps_target=5",
                        headers=admin_hdrs,
                        files={"file": ("sample_parking_lot.mp4", f, "video/mp4")},
                    )
                assert up.status_code == 201
                assert up.json()["source_type"] == "uploaded_file"
                assert up.json()["is_simulated"] is False

            # 8. Stop AI processing and verify analytics reflect persisted state
            stop_resp = await client.post(
                f"/video-sources/{sim_src['id']}/stop", headers=admin_hdrs
            )
            assert stop_resp.status_code == 200
            assert stop_resp.json()["status"] == "stopped"

            analytics = (await client.get("/analytics/overview", headers=admin_hdrs)).json()
            assert analytics["total_reservations"] >= 1
            assert analytics["total_violations"] >= 1
            assert analytics["occupied_count"] >= 1
    finally:
        backend_proc.terminate()
        ai_proc.terminate()
        backend_proc.wait(timeout=5)
        ai_proc.wait(timeout=5)


async def asyncio_recv(ws, timeout: float = 1.5) -> str:
    import asyncio

    try:
        return await asyncio.wait_for(ws.recv(), timeout=timeout)
    except asyncio.TimeoutError as exc:
        raise TimeoutError() from exc
