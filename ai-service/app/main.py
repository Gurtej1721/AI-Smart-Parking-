"""AI Computer Vision FastAPI Service."""

import asyncio
import threading
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from app.config import get_ai_settings
from app.detection.yolo_detector import YOLODetector
from app.pipeline import ParkingPipelineWorker

_workers: Dict[int, ParkingPipelineWorker] = {}
_workers_lock = threading.Lock()
_detector: Optional[YOLODetector] = None


def get_detector() -> YOLODetector:
    global _detector
    if _detector is None:
        settings = get_ai_settings()
        _detector = YOLODetector(
            model_path=settings.YOLO_MODEL_PATH,
            conf_threshold=settings.YOLO_TRACK_LOW_CONFIDENCE,
            use_gpu_if_available=settings.USE_GPU_IF_AVAILABLE,
        )
    return _detector


def verify_service_key(
    x_ai_service_key: str | None = Header(default=None, alias="X-AI-Service-Key"),
) -> None:
    settings = get_ai_settings()
    if not x_ai_service_key or x_ai_service_key != settings.AI_SERVICE_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid AI service API key.",
        )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    det = get_detector()
    # Warm up model weights when available unless in lightweight unit test mode
    if get_ai_settings().ENVIRONMENT != "test":
        try:
            det.load()
        except Exception:
            pass
    yield
    with _workers_lock:
        for worker in list(_workers.values()):
            worker.stop()
        _workers.clear()


app = FastAPI(
    title="SmartPark AI Computer Vision Service",
    version="1.0.0",
    lifespan=lifespan,
)


class StartSessionRequest(BaseModel):
    video_source_id: int
    ai_session_id: int
    source_type: str
    source_uri: str
    fps_target: float = 5.0
    resolution_width: int = 1280
    resolution_height: int = 720
    is_simulated: bool = False
    config_json: dict[str, Any] = {}


class StopSessionRequest(BaseModel):
    video_source_id: int


@app.get("/health")
def health() -> dict:
    det = get_detector()
    with _workers_lock:
        active = sum(1 for w in _workers.values() if w.metrics.status == "running")
    return {
        "status": "healthy",
        "model_path": str(det.model_path),
        "model_loaded": det.is_loaded,
        "device": det.device,
        "active_sessions": active,
    }


@app.post("/api/v1/sessions/start", dependencies=[Depends(verify_service_key)])
def start_session(payload: StartSessionRequest) -> dict:
    det = get_detector()
    with _workers_lock:
        existing = _workers.get(payload.video_source_id)
        if existing and existing.metrics.status == "running":
            return {
                "video_source_id": payload.video_source_id,
                "ai_session_id": existing.ai_session_id,
                "status": "running",
                "model_name": det.model_path.name,
                "device": det.device,
            }

        worker = ParkingPipelineWorker(
            video_source_id=payload.video_source_id,
            ai_session_id=payload.ai_session_id,
            source_type=payload.source_type,
            source_uri=payload.source_uri,
            fps_target=payload.fps_target,
            width=payload.resolution_width,
            height=payload.resolution_height,
            is_simulated=payload.is_simulated,
            detector=det,
        )
        _workers[payload.video_source_id] = worker
        worker.start()

    return {
        "video_source_id": payload.video_source_id,
        "ai_session_id": payload.ai_session_id,
        "status": "running",
        "model_name": det.model_path.name,
        "device": det.device,
    }


@app.post("/api/v1/sessions/stop", dependencies=[Depends(verify_service_key)])
def stop_session(payload: StopSessionRequest) -> dict:
    with _workers_lock:
        worker = _workers.pop(payload.video_source_id, None)
    if worker:
        worker.stop()
    return {"video_source_id": payload.video_source_id, "status": "stopped"}


@app.get("/api/v1/sessions/{video_source_id}/status", dependencies=[Depends(verify_service_key)])
def session_status(video_source_id: int) -> dict:
    with _workers_lock:
        worker = _workers.get(video_source_id)
    if not worker:
        raise HTTPException(status_code=404, detail="No worker session found.")
    return {
        "video_source_id": video_source_id,
        "ai_session_id": worker.ai_session_id,
        "status": worker.metrics.status,
        "frames_processed": worker.metrics.frames_processed,
        "vehicles_detected_total": worker.metrics.vehicles_detected_total,
        "events_emitted": worker.metrics.events_emitted,
        "avg_latency_ms": worker.metrics.avg_latency_ms,
        "fps_actual": worker.metrics.fps_actual,
        "error_message": worker.metrics.error_message,
    }


@app.get("/api/v1/streams/{video_source_id}/annotated.jpg", dependencies=[Depends(verify_service_key)])
def get_annotated_jpeg(video_source_id: int) -> Response:
    with _workers_lock:
        worker = _workers.get(video_source_id)
    if not worker:
        raise HTTPException(status_code=404, detail="Video source is not running.")
    jpg = worker.get_latest_jpeg()
    if not jpg:
        raise HTTPException(status_code=404, detail="Annotated frame not yet available.")
    return Response(content=jpg, media_type="image/jpeg")


@app.get("/api/v1/streams/{video_source_id}/annotated.mjpeg", dependencies=[Depends(verify_service_key)])
async def stream_annotated_mjpeg(video_source_id: int) -> StreamingResponse:
    async def frame_generator():
        while True:
            with _workers_lock:
                worker = _workers.get(video_source_id)
            if not worker:
                break
            jpg = worker.get_latest_jpeg()
            if jpg:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
                )
            await asyncio.sleep(0.25)

    return StreamingResponse(
        frame_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )
