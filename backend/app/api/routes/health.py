"""System and AI service health monitoring endpoints."""

from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.websocket_manager import ws_manager
from app.database.session import get_db
from app.models.ai_session import AIProcessingSession

router = APIRouter(prefix="/health", tags=["System Health"])


@router.get("")
async def system_health(db: Session = Depends(get_db)) -> dict:
    db_ok = False
    db_error = None
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        db_error = str(exc)

    settings = get_settings()
    ai_status = {"status": "unreachable", "device": "unknown", "active_sessions": 0}
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(f"{settings.AI_SERVICE_URL}/health")
            if resp.status_code == 200:
                ai_status = resp.json()
    except Exception as exc:
        ai_status["error"] = str(exc)

    running_db_sessions = 0
    if db_ok:
        running_db_sessions = (
            db.query(AIProcessingSession)
            .filter(AIProcessingSession.status.in_(("starting", "running")))
            .count()
        )

    return {
        "status": "healthy" if db_ok else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": {"connected": db_ok, "error": db_error},
        "ai_service": ai_status,
        "running_sessions_in_db": running_db_sessions,
        "websocket_clients": ws_manager.active_connections,
    }
