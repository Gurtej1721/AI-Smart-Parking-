"""HTTP client for authenticated AI-to-Backend context sync and event ingestion."""

from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.config import get_ai_settings
from app.occupancy.occupancy_analyzer import SlotDefinition


class BackendEventClient:
    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> None:
        settings = get_ai_settings()
        self.base_url = (base_url or settings.BACKEND_INTERNAL_URL).rstrip("/")
        self.api_key = api_key or settings.AI_SERVICE_API_KEY
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={"X-AI-Service-Key": self.api_key},
            timeout=8.0,
        )

    def fetch_context(self, video_source_id: int) -> tuple[bool, list[SlotDefinition], list[dict[str, Any]]]:
        resp = self._client.get(f"/api/v1/internal/ai/context/{video_source_id}")
        resp.raise_for_status()
        data = resp.json()
        slots = [
            SlotDefinition(
                slot_id=s["id"],
                slot_code=s["slot_code"],
                zone=s["zone"],
                slot_type=s["slot_type"],
                polygon_norm=[(float(p[0]), float(p[1])) for p in s.get("polygon_coords", [])],
                has_active_reservation=bool(s.get("has_active_reservation", False)),
                active_reservation_id=s.get("active_reservation_id"),
                expected_vehicle_type=s.get("expected_vehicle_type"),
                expected_plate=s.get("expected_plate"),
            )
            for s in data.get("slots", [])
        ]
        return bool(data.get("is_simulated", False)), slots, data.get("rules", [])

    def send_occupancy_event(
        self,
        *,
        slot_id: int,
        video_source_id: int,
        ai_session_id: int,
        new_status: str,
        vehicle_type: Optional[str],
        tracker_id: Optional[int],
        confidence: float,
        is_simulated: bool,
        snapshot_base64: Optional[str] = None,
        metadata_json: Optional[dict[str, Any]] = None,
    ) -> None:
        resp = self._client.post(
            "/api/v1/internal/ai/occupancy-event",
            json={
                "slot_id": slot_id,
                "video_source_id": video_source_id,
                "ai_session_id": ai_session_id,
                "new_status": new_status,
                "vehicle_type": vehicle_type,
                "tracker_id": tracker_id,
                "confidence": round(float(confidence), 4),
                "is_simulated": is_simulated,
                "snapshot_base64": snapshot_base64,
                "metadata_json": metadata_json or {},
                "occurred_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        resp.raise_for_status()

    def send_violation_event(
        self,
        *,
        event_type: str,
        severity: str,
        slot_id: Optional[int],
        reservation_id: Optional[int],
        video_source_id: int,
        ai_session_id: int,
        tracker_id: Optional[int],
        vehicle_type: Optional[str],
        ai_confidence: float,
        is_simulated: bool,
        evidence_image_base64: Optional[str],
        description: str,
        dedup_key: str,
    ) -> None:
        resp = self._client.post(
            "/api/v1/internal/ai/violation-event",
            json={
                "event_type": event_type,
                "severity": severity,
                "slot_id": slot_id,
                "reservation_id": reservation_id,
                "video_source_id": video_source_id,
                "ai_session_id": ai_session_id,
                "tracker_id": tracker_id,
                "vehicle_type": vehicle_type,
                "ai_confidence": round(float(ai_confidence), 4),
                "is_simulated": is_simulated,
                "evidence_image_base64": evidence_image_base64,
                "description": description,
                "dedup_key": dedup_key,
                "occurred_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        resp.raise_for_status()

    def send_heartbeat(
        self,
        *,
        ai_session_id: int,
        status: str,
        frames_processed: int,
        vehicles_detected_total: int,
        events_emitted: int,
        avg_latency_ms: float,
        fps_actual: float,
        error_message: Optional[str] = None,
    ) -> None:
        resp = self._client.post(
            "/api/v1/internal/ai/heartbeat",
            json={
                "ai_session_id": ai_session_id,
                "status": status,
                "frames_processed": frames_processed,
                "vehicles_detected_total": vehicles_detected_total,
                "events_emitted": events_emitted,
                "avg_latency_ms": round(avg_latency_ms, 2),
                "fps_actual": round(fps_actual, 2),
                "error_message": error_message,
            },
        )
        resp.raise_for_status()

    def close(self) -> None:
        self._client.close()
