"""User management schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: Literal["user", "security", "admin"]
    phone: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserAdminCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["user", "security", "admin"] = "user"
    phone: Optional[str] = Field(default=None, max_length=32)


class UserAdminUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    role: Optional[Literal["user", "security", "admin"]] = None
    phone: Optional[str] = Field(default=None, max_length=32)
    is_active: Optional[bool] = None
