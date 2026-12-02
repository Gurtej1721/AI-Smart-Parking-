"""Authentication routes: register, login, current profile."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.rate_limit import enforce_auth_rate_limit
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest, UserSummary
from app.services.auth_service import authenticate_user, register_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(
    payload: UserRegisterRequest,
    request: Request,
    _: None = Depends(enforce_auth_rate_limit),
    db: Session = Depends(get_db),
) -> TokenResponse:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    return register_user(db, payload, ip_address=ip, user_agent=ua)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: UserLoginRequest,
    request: Request,
    _: None = Depends(enforce_auth_rate_limit),
    db: Session = Depends(get_db),
) -> TokenResponse:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    return authenticate_user(db, payload, ip_address=ip, user_agent=ua)


@router.get("/me", response_model=UserSummary)
def get_me(current_user: User = Depends(get_current_user)) -> UserSummary:
    return UserSummary.model_validate(current_user)
