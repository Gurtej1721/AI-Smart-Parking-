"""Video source management and AI pipeline orchestration service."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import mask_sensitive_uri
from app.models.ai_session import AIProcessingSession
from app.models.video_source import VideoSource
from app.schemas.video_source import VideoSourceCreate, VideoSourceOut


def serialize_video_source(src: VideoSource) -> VideoSourceOut:
    return VideoSourceOut(
        id=src.id,
        name=src.name,
        source_type=src.source_type,
        source_uri_masked=mask_sensitive_uri(src.source_uri) or "",
        status=src.status,
        fps_target=src.fps_target,
        resolution_width=src.resolution_width,
        resolution_height=src.resolution_height,
        is_simulated=src.is_simulated,
        config_json=src.config_json or {},
        last_frame_at=src.last_frame_at,
        last_error=src.last_error,
        created_at=src.created_at,
        updated_at=src.updated_at,
    )


def create_video_source(db: Session, payload: VideoSourceCreate) -> VideoSource:
    existing = db.query(VideoSource).filter(VideoSource.name == payload.name).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A video source with this name already exists.",
        )

    if payload.source_type == "uploaded_file":
        uri_path = Path(payload.source_uri)
        if not uri_path.exists():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded video file path does not exist on server.",
            )

    is_simulated = (
        payload.is_simulated
        if payload.is_simulated is not None
        else payload.source_type == "simulated"
    )
    if payload.source_type == "simulated":
        is_simulated = True

    src = VideoSource(
        name=payload.name.strip(),
        source_type=payload.source_type,
        source_uri=payload.source_uri.strip(),
        status="idle",
        fps_target=payload.fps_target,
        resolution_width=payload.resolution_width,
        resolution_height=payload.resolution_height,
        is_simulated=is_simulated,
        config_json=payload.config_json,
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return src


async def start_video_source_processing(
    db: Session, source_id: int
) -> tuple[VideoSource, AIProcessingSession]:
    src = db.query(VideoSource).filter(VideoSource.id == source_id).first()
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video source not found.")
    if src.source_type == "rtsp_future":
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Physical RTSP/IP camera streaming is deferred to hardware integration phase.",
        )

    active_session = (
        db.query(AIProcessingSession)
        .filter(
            AIProcessingSession.video_source_id == src.id,
            AIProcessingSession.status.in_(("starting", "running")),
        )
        .first()
    )
    if active_session:
        return src, active_session

    session = AIProcessingSession(
        video_source_id=src.id,
        status="starting",
        is_simulated=src.is_simulated,
        started_at=datetime.now(timezone.utc),
        last_heartbeat_at=datetime.now(timezone.utc),
    )
    db.add(session)
    src.status = "running"
    src.last_error = None
    db.commit()
    db.refresh(session)
    db.refresh(src)

    settings = get_settings()
    request_body: dict[str, Any] = {
        "video_source_id": src.id,
        "ai_session_id": session.id,
        "source_type": src.source_type,
        "source_uri": src.source_uri,
        "fps_target": src.fps_target,
        "resolution_width": src.resolution_width,
        "resolution_height": src.resolution_height,
        "is_simulated": src.is_simulated,
        "config_json": src.config_json or {},
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{settings.AI_SERVICE_URL}/api/v1/sessions/start",
                json=request_body,
                headers={"X-AI-Service-Key": settings.AI_SERVICE_API_KEY},
            )
            if resp.status_code >= 400:
                detail = resp.text
                raise RuntimeError(f"AI service returned {resp.status_code}: {detail}")
            data = resp.json()
            session.status = "running"
            session.model_name = data.get("model_name", session.model_name)
            session.device = data.get("device", session.device)
            db.commit()
            db.refresh(session)
    except Exception as exc:
        session.status = "failed"
        session.error_message = str(exc)
        session.stopped_at = datetime.now(timezone.utc)
        src.status = "error"
        src.last_error = str(exc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to start AI processing session: {exc}",
        ) from exc

    return src, session


async def stop_video_source_processing(db: Session, source_id: int) -> VideoSource:
    src = db.query(VideoSource).filter(VideoSource.id == source_id).first()
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video source not found.")

    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            await client.post(
                f"{settings.AI_SERVICE_URL}/api/v1/sessions/stop",
                json={"video_source_id": src.id},
                headers={"X-AI-Service-Key": settings.AI_SERVICE_API_KEY},
            )
    except Exception:
        # Even if AI worker already stopped/unreachable, mark session stopped in DB cleanly.
        pass

    now = datetime.now(timezone.utc)
    open_sessions = (
        db.query(AIProcessingSession)
        .filter(
            AIProcessingSession.video_source_id == src.id,
            AIProcessingSession.status.in_(("starting", "running", "stopping")),
        )
        .all()
    )
    for sess in open_sessions:
        sess.status = "completed"
        sess.stopped_at = now

    src.status = "stopped"
    db.commit()
    db.refresh(src)
    return src
