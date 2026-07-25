import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import UserRole


class UserBase(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=72)  # bcrypt's hard input limit
    role: UserRole


class UserOut(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: UserRole
    trust_score: int
    reputation_rank: int
    is_active: bool
    created_at: datetime


class UserPublicProfile(BaseModel):
    """Minimal profile exposed to counterparties (e.g. delivery agent sees buyer name only)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    trust_score: int
    reputation_rank: int
