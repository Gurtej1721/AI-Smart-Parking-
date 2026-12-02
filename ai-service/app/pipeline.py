"""End-to-end AI video processing pipeline worker."""

import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Optional

from app.config import get_ai_settings
from app.detection.yolo_detector import YOLODetector
from app.events.backend_client import BackendEventClient
from app.events.lifecycle import EventLifecycleTracker
from app.occupancy.occupancy_analyzer import OccupancyAnalyzer, SlotDefinition
from app.tracking.vehicle_tracker import VehicleTracker
from app.video.annotator import encode_frame_base64, encode_frame_jpeg, render_annotated_frame
from app.video.source_manager import VideoSourceError, VideoSourceReader
from app.violations.violation_engine import ViolationEngine

logger = logging.getLogger(__name__)


@dataclass
class SessionMetrics:
    frames_processed: int = 0
    vehicles_detected_total: int = 0
    events_emitted: int = 0
    avg_latency_ms: float = 0.0
    fps_actual: float = 0.0
    status: str = "starting"
    error_message: Optional[str] = None


class ParkingPipelineWorker:
    """Runs detection -> ByteTrack -> occupancy -> violation evaluation in a worker thread."""

    def __init__(
        self,
        *,
        video_source_id: int,
        ai_session_id: int,
        source_type: str,
        source_uri: str,
        fps_target: float,
        width: int,
        height: int,
        is_simulated: bool,
        detector: YOLODetector,
        backend_client: Optional[BackendEventClient] = None,
    ) -> None:
        settings = get_ai_settings()
        self.video_source_id = video_source_id
        self.ai_session_id = ai_session_id
        self.source_type = source_type
        self.source_uri = source_uri
        self.fps_target = max(0.5, min(30.0, fps_target))
        self.width = width
        self.height = height
        self.is_simulated = is_simulated or (source_type == "simulated")

        self.detector = detector
        self.tracker = VehicleTracker(
            high_thresh=0.22,
            new_track_thresh=0.22,
            low_thresh=settings.YOLO_TRACK_LOW_CONFIDENCE,
        )
        self.occupancy = OccupancyAnalyzer(
            iou_threshold=settings.OCCUPANCY_IOU_THRESHOLD,
            high_confidence=settings.YOLO_CONFIDENCE_THRESHOLD,
            confirm_frames=settings.OCCUPANCY_CONFIRM_FRAMES,
            departure_frames=settings.DEPARTURE_CONFIRM_FRAMES,
        )
        self.violations = ViolationEngine(
            default_temporal_sec=settings.VIOLATION_TEMPORAL_SECONDS,
        )
        self.lifecycle = EventLifecycleTracker()
        self.client = backend_client or BackendEventClient()

        self.metrics = SessionMetrics()
        self._stop_event = threading.Event()
        self._frame_lock = threading.Lock()
        self._latest_jpeg: Optional[bytes] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5.0)

    def get_latest_jpeg(self) -> Optional[bytes]:
        with self._frame_lock:
            return self._latest_jpeg

    def _run_loop(self) -> None:
        reader = VideoSourceReader(
            source_type=self.source_type,
            source_uri=self.source_uri,
            width=self.width,
            height=self.height,
        )
        try:
            reader.open()
        except VideoSourceError as exc:
            self.metrics.status = "failed"
            self.metrics.error_message = str(exc)
            try:
                self.client.send_heartbeat(
                    ai_session_id=self.ai_session_id,
                    status="failed",
                    frames_processed=0,
                    vehicles_detected_total=0,
                    events_emitted=0,
                    avg_latency_ms=0.0,
                    fps_actual=0.0,
                    error_message=str(exc),
                )
            except Exception:
                logger.exception("Failed to send failure heartbeat")
            return

        self.metrics.status = "running"
        start_wall = time.monotonic()
        last_context_fetch = -999.0
        last_heartbeat = -999.0
        slots: list[SlotDefinition] = []
        rules: list[dict[str, Any]] = []
        latency_sum = 0.0
        frame_interval = 1.0 / self.fps_target

        try:
            while not self._stop_event.is_set():
                loop_start = time.monotonic()
                elapsed = loop_start - start_wall

                if loop_start - last_context_fetch >= 3.0:
                    try:
                        ctx_sim, slots, rules = self.client.fetch_context(self.video_source_id)
                        self.is_simulated = self.is_simulated or ctx_sim
                        last_context_fetch = loop_start
                    except Exception as exc:
                        logger.warning("Context refresh failed: %s", exc)

                try:
                    frame_bgr, sim_dets = reader.read(elapsed, slots)
                except VideoSourceError as exc:
                    self.metrics.status = "failed"
                    self.metrics.error_message = str(exc)
                    break

                fh, fw = frame_bgr.shape[:2]

                # Detection stage: real YOLO inference for video/webcam; explicit labeled sim detections for simulator
                detections = sim_dets if sim_dets is not None else self.detector.detect(frame_bgr)
                tracks = self.tracker.update(detections, frame_bgr=frame_bgr, timestamp_sec=elapsed)
                decisions, track_overlaps = self.occupancy.analyze(
                    slots=slots,
                    tracks=tracks,
                    frame_width=fw,
                    frame_height=fh,
                )
                violation_cands = self.violations.evaluate(
                    slots=slots,
                    decisions=decisions,
                    tracks=tracks,
                    track_slot_overlaps=track_overlaps,
                    rules=rules,
                    timestamp_sec=elapsed,
                )

                annotated = render_annotated_frame(
                    frame_bgr,
                    slots=slots,
                    decisions=decisions,
                    tracks=tracks,
                    violations=violation_cands,
                    is_simulated=self.is_simulated,
                )
                jpeg_bytes = encode_frame_jpeg(annotated, quality=80)
                with self._frame_lock:
                    self._latest_jpeg = jpeg_bytes

                # Emit occupancy state transitions
                for dec in decisions:
                    if self.lifecycle.should_emit_occupancy(
                        dec.slot_id, dec.confirmed_status, elapsed, dec.changed
                    ):
                        try:
                            self.client.send_occupancy_event(
                                slot_id=dec.slot_id,
                                video_source_id=self.video_source_id,
                                ai_session_id=self.ai_session_id,
                                new_status=dec.confirmed_status,
                                vehicle_type=(
                                    dec.matched_track.vehicle_type if dec.matched_track else None
                                ),
                                tracker_id=(
                                    dec.matched_track.track_id if dec.matched_track else None
                                ),
                                confidence=dec.confidence,
                                is_simulated=self.is_simulated,
                                metadata_json={"overlap_iou": round(dec.overlap_iou, 3)},
                            )
                            self.metrics.events_emitted += 1
                        except Exception as exc:
                            logger.warning("Failed to send occupancy event: %s", exc)

                # Emit verified violations with evidence image snapshot
                if violation_cands:
                    ev_b64 = encode_frame_base64(annotated, quality=72)
                    for vio in violation_cands:
                        try:
                            self.client.send_violation_event(
                                event_type=vio.event_type,
                                severity=vio.severity,
                                slot_id=vio.slot_id,
                                reservation_id=vio.reservation_id,
                                video_source_id=self.video_source_id,
                                ai_session_id=self.ai_session_id,
                                tracker_id=vio.tracker_id,
                                vehicle_type=vio.vehicle_type,
                                ai_confidence=vio.ai_confidence,
                                is_simulated=self.is_simulated,
                                evidence_image_base64=ev_b64,
                                description=vio.description,
                                dedup_key=vio.dedup_key,
                            )
                            self.metrics.events_emitted += 1
                        except Exception as exc:
                            logger.warning("Failed to send violation event: %s", exc)

                proc_ms = (time.monotonic() - loop_start) * 1000.0
                self.metrics.frames_processed += 1
                self.metrics.vehicles_detected_total += len(detections)
                latency_sum += proc_ms
                self.metrics.avg_latency_ms = latency_sum / self.metrics.frames_processed
                self.metrics.fps_actual = self.metrics.frames_processed / max(0.1, elapsed)

                if loop_start - last_heartbeat >= 2.0:
                    try:
                        self.client.send_heartbeat(
                            ai_session_id=self.ai_session_id,
                            status="running",
                            frames_processed=self.metrics.frames_processed,
                            vehicles_detected_total=self.metrics.vehicles_detected_total,
                            events_emitted=self.metrics.events_emitted,
                            avg_latency_ms=self.metrics.avg_latency_ms,
                            fps_actual=self.metrics.fps_actual,
                        )
                        last_heartbeat = loop_start
                    except Exception as exc:
                        logger.warning("Failed to send heartbeat: %s", exc)

                sleep_time = frame_interval - (time.monotonic() - loop_start)
                if sleep_time > 0:
                    self._stop_event.wait(sleep_time)
        finally:
            reader.close()
            if self.metrics.status == "running":
                self.metrics.status = "completed"
            try:
                self.client.send_heartbeat(
                    ai_session_id=self.ai_session_id,
                    status=self.metrics.status,
                    frames_processed=self.metrics.frames_processed,
                    vehicles_detected_total=self.metrics.vehicles_detected_total,
                    events_emitted=self.metrics.events_emitted,
                    avg_latency_ms=self.metrics.avg_latency_ms,
                    fps_actual=self.metrics.fps_actual,
                    error_message=self.metrics.error_message,
                )
            except Exception:
                pass
            self.client.close()
