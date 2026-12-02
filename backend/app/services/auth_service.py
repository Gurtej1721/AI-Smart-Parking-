"""Authentication and user registration domain service."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest, UserSummary
from app.services.audit_service import record_audit_log


def register_user(
    db: Session,
    payload: UserRegisterRequest,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> TokenResponse:
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role="user",
        phone=payload.phone,
        is_active=True,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        action="user_registered",
        resource_type="user",
        resource_id=user.id,
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
        details={"email": user.email, "role": user.role},
    )
    db.commit()
    db.refresh(user)

    settings = get_settings()
    token = create_access_token(subject=user.id, role=user.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserSummary.model_validate(user),
    )


def authenticate_user(
    db: Session,
    payload: UserLoginRequest,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> TokenResponse:
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        record_audit_log(
            db,
            action="login_failed",
            resource_type="user",
            ip_address=ip_address,
            user_agent=user_agent,
            details={"email": payload.email},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account is deactivated.",
        )

    record_audit_log(
        db,
        action="login_succeeded",
        resource_type="user",
        resource_id=user.id,
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()

    settings = get_settings()
    token = create_access_token(subject=user.id, role=user.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserSummary.model_validate(user),
    )
