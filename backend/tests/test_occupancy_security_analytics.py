"""Tests for AI occupancy ingestion, security lifecycle, privacy masking, analytics, and WebSockets."""

from app.core.config import get_settings
from tests.conftest import auth_headers


def test_ai_events_security_lifecycle_and_analytics(client):
    settings = get_settings()
    ai_hdrs = {"X-AI-Service-Key": settings.AI_SERVICE_API_KEY}
    sec_hdrs = auth_headers(client, "security@smartpark.ai", "SecurityPass123!")
    admin_hdrs = auth_headers(client, "admin@smartpark.ai", "AdminPass123!")
    user_hdrs = auth_headers(client, "driver@smartpark.ai", "DriverPass123!")

    # AI key required
    assert client.get("/api/v1/internal/ai/context/1").status_code == 401

    ctx = client.get("/api/v1/internal/ai/context/1", headers=ai_hdrs)
    assert ctx.status_code == 200
    ctx_data = ctx.json()
    assert ctx_data["is_simulated"] is True
    slot_a2 = next(s for s in ctx_data["slots"] if s["slot_code"] == "A-02")

    # Push occupancy event
    occ_resp = client.post(
        "/api/v1/internal/ai/occupancy-event",
        headers=ai_hdrs,
        json={
            "slot_id": slot_a2["id"],
            "video_source_id": 1,
            "new_status": "occupied",
            "vehicle_type": "car",
            "tracker_id": 7,
            "confidence": 0.91,
            "is_simulated": True,
        },
    )
    assert occ_resp.status_code == 200
    assert occ_resp.json()["slot"]["display_state"] == "occupied"

    # Push violation event + test deduplication
    vio_payload = {
        "event_type": "restricted_zone_parking",
        "severity": "critical",
        "slot_id": slot_a2["id"],
        "video_source_id": 1,
        "tracker_id": 7,
        "vehicle_type": "car",
        "ai_confidence": 0.88,
        "is_simulated": True,
        "description": "Vehicle parked inside restricted zone.",
        "dedup_key": "restricted_zone_slot_a2_t7",
    }
    vio1 = client.post("/api/v1/internal/ai/violation-event", headers=ai_hdrs, json=vio_payload)
    assert vio1.status_code == 200
    assert vio1.json()["created_new"] is True
    event_id = vio1.json()["event"]["id"]

    # Duplicate within dedup window does not create a second incident
    vio2 = client.post("/api/v1/internal/ai/violation-event", headers=ai_hdrs, json=vio_payload)
    assert vio2.status_code == 200
    assert vio2.json()["created_new"] is False
    assert vio2.json()["event"]["id"] == event_id

    # Slot display_state reflects active violation
    slot_state = client.get(f"/api/v1/slots/{slot_a2['id']}", headers=user_hdrs).json()
    assert slot_state["display_state"] == "violation"

    # Security acknowledges, investigates, and resolves incident
    ack = client.post(
        f"/api/v1/security-events/{event_id}/acknowledge",
        headers=sec_hdrs,
        json={"notes": "Guard dispatched"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"

    inv = client.post(f"/api/v1/security-events/{event_id}/investigate", headers=sec_hdrs)
    assert inv.status_code == 200
    assert inv.json()["status"] == "investigating"

    res = client.post(
        f"/api/v1/security-events/{event_id}/resolve",
        headers=sec_hdrs,
        json={"status": "resolved", "resolution_notes": "Driver relocated vehicle cleanly."},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "resolved"

    # Violation flag clears once resolved
    slot_after = client.get(f"/api/v1/slots/{slot_a2['id']}", headers=user_hdrs).json()
    assert slot_after["violation_active"] is False

    # Video source credential masking check
    rtsp_src = client.post(
        "/api/v1/video-sources",
        headers=admin_hdrs,
        json={
            "name": "Future Gate RTSP",
            "source_type": "rtsp_future",
            "source_uri": "rtsp://camadmin:SuperSecret123@10.0.5.42:554/stream1",
        },
    )
    assert rtsp_src.status_code == 201
    masked = rtsp_src.json()["source_uri_masked"]
    assert "SuperSecret123" not in masked
    assert "camadmin" not in masked

    # Analytics reflects persisted DB state
    analytics = client.get("/api/v1/analytics/overview", headers=admin_hdrs)
    assert analytics.status_code == 200
    a_data = analytics.json()
    assert a_data["total_capacity"] >= 9
    assert a_data["occupied_count"] >= 1
    assert a_data["total_violations"] >= 1
    assert a_data["open_violations"] == 0


def test_websocket_receives_live_occupancy_broadcast(client):
    settings = get_settings()
    ai_hdrs = {"X-AI-Service-Key": settings.AI_SERVICE_API_KEY}
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "driver@smartpark.ai", "password": "DriverPass123!"},
    )
    token = login.json()["access_token"]

    slots = client.get("/api/v1/slots", headers={"Authorization": f"Bearer {token}"}).json()
    slot_a1 = next(s for s in slots if s["slot_code"] == "A-01")

    with client.websocket_connect(f"/ws/live?token={token}") as ws:
        hello = ws.receive_json()
        assert hello["event"] == "connected"

        resp = client.post(
            "/api/v1/internal/ai/occupancy-event",
            headers=ai_hdrs,
            json={
                "slot_id": slot_a1["id"],
                "video_source_id": 1,
                "new_status": "occupied",
                "vehicle_type": "car",
                "tracker_id": 12,
                "confidence": 0.94,
                "is_simulated": True,
            },
        )
        assert resp.status_code == 200

        msg = ws.receive_json()
        assert msg["event"] == "slot_occupancy_updated"
        assert msg["payload"]["slot_code"] == "A-01"
        assert msg["payload"]["display_state"] == "occupied"
