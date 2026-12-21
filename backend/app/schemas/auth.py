"""Authentication, user management, role, and preference schemas."""

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    """Credentials for session login."""

    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)


class UserPreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    language: str
    default_post_id: Optional[uuid.UUID] = None
    sidebar_collapsed: bool
    date_format: str


class UserPreferenceUpdate(BaseModel):
    language: Optional[str] = Field(default=None, pattern="^(en|hi|mr)$")
    default_post_id: Optional[uuid.UUID] = None
    sidebar_collapsed: Optional[bool] = None
    date_format: Optional[str] = Field(default=None, max_length=20)


class PostSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    is_active: bool


class RoleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: Optional[str] = None
    is_system: bool


class AuthUserOut(BaseModel):
    """Authenticated user profile with effective roles, permissions, and post scope."""

    id: uuid.UUID
    username: str
    email: str
    full_name: str
    is_active: bool
    can_access_all_posts: bool
    primary_post_id: Optional[uuid.UUID] = None
    roles: List[str]
    permissions: List[str]
    posts: List[PostSummary]
    preference: Optional[UserPreferenceOut] = None
    csrf_token: Optional[str] = None


class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    email: str
    full_name: str
    is_active: bool
    can_access_all_posts: bool
    primary_post_id: Optional[uuid.UUID] = None
    last_login_at: Optional[datetime] = None
    created_at: datetime
    roles: List[RoleSummary]
    posts: List[PostSummary]


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern="^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    is_active: bool = True
    can_access_all_posts: bool = False
    primary_post_id: Optional[uuid.UUID] = None
    role_codes: List[str] = Field(min_length=1)
    post_ids: List[uuid.UUID] = Field(default_factory=list)


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    is_active: Optional[bool] = None
    can_access_all_posts: Optional[bool] = None
    primary_post_id: Optional[uuid.UUID] = None
    role_codes: Optional[List[str]] = None
    post_ids: Optional[List[uuid.UUID]] = None


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    module: str
    description: Optional[str] = None


class RoleDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: Optional[str] = None
    is_system: bool
    permissions: List[PermissionOut]


class RolePermissionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=255)
    permission_codes: List[str]
