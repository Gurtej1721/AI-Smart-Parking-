"""Parking rule configuration routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.database.session import get_db
from app.models.parking_rule import ParkingRule
from app.models.user import User
from app.schemas.parking_rule import ParkingRuleCreate, ParkingRuleOut, ParkingRuleUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/rules", tags=["Parking Rules"])


@router.get("", response_model=list[ParkingRuleOut])
def list_rules(
    _: User = Depends(require_roles("admin", "security")),
    db: Session = Depends(get_db),
) -> list[ParkingRuleOut]:
    rules = db.query(ParkingRule).order_by(ParkingRule.id.asc()).all()
    return [ParkingRuleOut.model_validate(r) for r in rules]


@router.post("", response_model=ParkingRuleOut, status_code=201)
def create_rule(
    payload: ParkingRuleCreate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ParkingRuleOut:
    if db.query(ParkingRule).filter(ParkingRule.name == payload.name).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A rule with this name already exists.",
        )

    rule = ParkingRule(**payload.model_dump())
    db.add(rule)
    db.flush()
    record_audit_log(
        db,
        action="rule_created",
        resource_type="parking_rule",
        resource_id=rule.id,
        user_id=admin.id,
        details={"name": rule.name, "rule_type": rule.rule_type},
    )
    db.commit()
    db.refresh(rule)
    return ParkingRuleOut.model_validate(rule)


@router.patch("/{rule_id}", response_model=ParkingRuleOut)
def update_rule(
    rule_id: int,
    payload: ParkingRuleUpdate,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ParkingRuleOut:
    rule = db.query(ParkingRule).filter(ParkingRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking rule not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(rule, field, value)

    record_audit_log(
        db,
        action="rule_updated",
        resource_type="parking_rule",
        resource_id=rule.id,
        user_id=admin.id,
        details=updates,
    )
    db.commit()
    db.refresh(rule)
    return ParkingRuleOut.model_validate(rule)
