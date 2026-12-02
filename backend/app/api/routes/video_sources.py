"""Video source management, safe file upload, AI start/stop, and annotated stream proxy."""

from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.config import get_settings
from app.core.websocket_manager import ws_manager
from app.database.session import get_db
from app.models.ai_session import AIProcessingSession
from app.models.user import User
from app.models.video_source import VideoSource
from app.schemas.analytics import AISessionOut
from app.schemas.video_source import VideoSourceCreate, VideoSourceOut, VideoSourceUpdate
from app.services.audit_service import record_audit_log
from app.services.video_source_service import (
    create_video_source,
    serialize_video_source,
    start_video_source_processing,
    stop_video_source_processing,
)

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
router = APIRouter(prefix="/video-sources", tags=["Video Sources"])


@router.get("", response_model=list[VideoSourceOut])
def list_video_sources(
    _: User = Depends(require_roles("admin", "security")),
    db: Session = Depends(get_db),
) -> list[VideoSourceOut]:
    sources = db.query(VideoSource).order_by(VideoSource.id.asc()).all()
    return [serialize_video_source(s) for s in sources]


@router.post("", response_model=VideoSourceOut, status_code=201)
def add_video_source(
    payload: VideoSourceCreate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> VideoSourceOut:
    src = create_video_source(db, payload)
    record_audit_log(
        db,
        action="video_source_created",
        resource_type="video_source",
        resource_id=src.id,
        user_id=admin.id,
        details={"name": src.name, "source_type": src.source_type, "is_simulated": src.is_simulated},
    )
    db.commit()
    return serialize_video_source(src)


@router.post("/upload", response_model=VideoSourceOut, status_code=201)
async def upload_video_file(
    name: str = Query(min_length=2, max_length=120),
    fps_target: float = Query(default=5.0, ge=0.5, le=30.0),
    file: UploadFile = File(...),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> VideoSourceOut:
    filename = Path(file.filename or "upload.mp4").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported video format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}",
        )

    settings = get_settings()
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid4().hex[:12]}_{filename}"
    dest = (upload_dir / safe_name).resolve()

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    total_bytes = 0
    with dest.open("wb") as out_f:
        while chunk := await file.read(1024 * 1024):
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                out_f.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"Uploaded video exceeds {settings.MAX_UPLOAD_MB} MB limit.",
                )
            out_f.write(chunk)

    if total_bytes == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded video file is empty.",
        )

    src = create_video_source(
        db,
        VideoSourceCreate(
            name=name,
            source_type="uploaded_file",
            source_uri=str(dest),
            fps_target=fps_target,
            is_simulated=False,
            config_json={"original_filename": filename, "size_bytes": total_bytes},
        ),
    )
    record_audit_log(
        db,
        action="video_file_uploaded",
        resource_type="video_source",
        resource_id=src.id,
        user_id=admin.id,
        details={"filename": filename, "size_bytes": total_bytes},
    )
    db.commit()
    return serialize_video_source(src)


@router.patch("/{source_id}", response_model=VideoSourceOut)
def update_video_source(
    source_id: int,
    payload: VideoSourceUpdate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> VideoSourceOut:
    src = db.query(VideoSource).filter(VideoSource.id == source_id).first()
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video source not found.")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(src, field, val)

    record_audit_log(
        db,
        action="video_source_updated",
        resource_type="video_source",
        resource_id=src.id,
        user_id=admin.id,
    )
    db.commit()
    db.refresh(src)
    return serialize_video_source(src)


@router.post("/{source_id}/start", response_model=AISessionOut)
async def start_processing(
    source_id: int,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AISessionOut:
    src, session = await start_video_source_processing(db, source_id)
    record_audit_log(
        db,
        action="ai_session_started",
        resource_type="video_source",
        resource_id=src.id,
        user_id=admin.id,
        details={"ai_session_id": session.id, "is_simulated": src.is_simulated},
    )
    db.commit()
    await ws_manager.broadcast(
        "ai_service_status_changed",
        {
            "video_source_id": src.id,
            "ai_session_id": session.id,
            "status": session.status,
            "is_simulated": src.is_simulated,
        },
    )
    return AISessionOut.model_validate(session)


@router.post("/{source_id}/stop", response_model=VideoSourceOut)
async def stop_processing(
    source_id: int,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> VideoSourceOut:
    src = await stop_video_source_processing(db, source_id)
    record_audit_log(
        db,
        action="ai_session_stopped",
        resource_type="video_source",
        resource_id=src.id,
        user_id=admin.id,
    )
    db.commit()
    await ws_manager.broadcast(
        "ai_service_status_changed",
        {
            "video_source_id": src.id,
            "status": src.status,
            "is_simulated": src.is_simulated,
        },
    )
    return serialize_video_source(src)


@router.get("/{source_id}/sessions", response_model=list[AISessionOut])
def get_source_sessions(
    source_id: int,
    _: User = Depends(require_roles("admin", "security")),
    db: Session = Depends(get_db),
) -> list[AISessionOut]:
    sessions = (
        db.query(AIProcessingSession)
        .filter(AIProcessingSession.video_source_id == source_id)
        .order_by(AIProcessingSession.started_at.desc())
        .limit(20)
        .all()
    )
    return [AISessionOut.model_validate(s) for s in sessions]


@router.get("/{source_id}/annotated-frame")
async def get_annotated_frame(
    source_id: int,
    _: User = Depends(require_roles("admin", "security")),
    db: Session = Depends(get_db),
) -> Response:
    src = db.query(VideoSource).filter(VideoSource.id == source_id).first()
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video source not found.")

    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{settings.AI_SERVICE_URL}/api/v1/streams/{source_id}/annotated.jpg",
                headers={"X-AI-Service-Key": settings.AI_SERVICE_API_KEY},
            )
            if resp.status_code == 404:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="No annotated frame available yet for this source.",
                )
            resp.raise_for_status()
            return Response(content=resp.content, media_type="image/jpeg")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch annotated frame from AI service: {exc}",
        ) from exc
