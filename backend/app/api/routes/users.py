"""Admin user management routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.security import hash_password
from app.database.session import get_db
from app.models.user import User
from app.schemas.user import UserAdminCreate, UserAdminUpdate, UserOut
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=list[UserOut])
def list_users(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    users = db.query(User).order_by(User.id.asc()).all()
    return [UserOut.model_validate(u) for u in users]


@router.post("", response_model=UserOut, status_code=201)
def create_user_by_admin(
    payload: UserAdminCreate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    email = str(payload.email).strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        phone=payload.phone,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        action="admin_user_created",
        resource_type="user",
        resource_id=user.id,
        user_id=admin.id,
        details={"role": user.role, "email": user.email},
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.patch("/{user_id}", response_model=UserOut)
def update_user_by_admin(
    user_id: int,
    payload: UserAdminUpdate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user.id == admin.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own active account.",
        )

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, val)

    record_audit_log(
        db,
        action="admin_user_updated",
        resource_type="user",
        resource_id=user.id,
        user_id=admin.id,
        details=payload.model_dump(exclude_unset=True),
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
