"""Authentication and user session Pydantic schemas."""

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class PostBriefOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    office_designation: str
    is_active: bool


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: Optional[str] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    email: EmailStr
    full_name: str
    is_active: bool
    can_access_all_posts: bool
    preferred_language: str
    last_login_at: Optional[datetime] = None
    roles: List[RoleOut]
    assigned_posts: List[PostBriefOut]
    permissions: List[str] = Field(default_factory=list)


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=1, max_length=200)


class LoginResponse(BaseModel):
    user: UserOut
    csrf_token: str


class LanguagePreferenceRequest(BaseModel):
    preferred_language: str = Field(pattern="^(en|hi|mr)$")
