"""Analytics, AI session metrics, and audit log endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models.ai_session import AIProcessingSession
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.analytics import AISessionOut, AnalyticsOverview
from app.services.analytics_service import build_analytics_overview

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=AnalyticsOverview)
def get_analytics_overview(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsOverview:
    return build_analytics_overview(db)


@router.get("/ai-sessions", response_model=list[AISessionOut])
def get_ai_sessions(
    limit: int = Query(default=25, ge=1, le=100),
    _: User = Depends(require_roles("admin", "security")),
    db: Session = Depends(get_db),
) -> list[AISessionOut]:
    sessions = (
        db.query(AIProcessingSession)
        .order_by(AIProcessingSession.started_at.desc())
        .limit(limit)
        .all()
    )
    return [AISessionOut.model_validate(s) for s in sessions]


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "ip_address": l.ip_address,
            "details_json": l.details_json,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
