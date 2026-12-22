"""Admin schemas for posts, users, roles, and audit logs."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.auth import PostBriefOut, RoleOut


class PostCreate(BaseModel):
    code: str = Field(min_length=2, max_length=24)
    name: str = Field(min_length=2, max_length=150)
    office_designation: str = Field(min_length=2, max_length=120, default="IPF - HQ")
    is_active: bool = True


class PostUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    office_designation: Optional[str] = Field(default=None, min_length=2, max_length=120)
    is_active: Optional[bool] = None


class PostOut(PostBriefOut):
    created_at: datetime
    updated_at: datetime


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern="^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=10, max_length=200)
    is_active: bool = True
    can_access_all_posts: bool = False
    preferred_language: str = Field(default="en", pattern="^(en|hi|mr)$")
    role_codes: List[str] = Field(min_length=1)
    post_ids: List[uuid.UUID] = Field(default_factory=list)


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    password: Optional[str] = Field(default=None, min_length=10, max_length=200)
    is_active: Optional[bool] = None
    can_access_all_posts: Optional[bool] = None
    preferred_language: Optional[str] = Field(default=None, pattern="^(en|hi|mr)$")
    role_codes: Optional[List[str]] = None
    post_ids: Optional[List[uuid.UUID]] = None


class UserAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    email: EmailStr
    full_name: str
    is_active: bool
    can_access_all_posts: bool
    preferred_language: str
    last_login_at: Optional[datetime] = None
    created_at: datetime
    roles: List[RoleOut]
    assigned_posts: List[PostBriefOut]


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    actor_username: Optional[str] = None
    post_id: Optional[uuid.UUID] = None
    post_code: Optional[str] = None
    sheet_id: Optional[uuid.UUID] = None
    action: str
    details_json: Dict[str, Any]
    ip_address: Optional[str] = None
    created_at: datetime
