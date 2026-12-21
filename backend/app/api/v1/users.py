"""User management endpoints (Admin only)."""

import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, require_permissions
from app.core.database import get_db
from app.core.security import hash_password
from app.middleware.rate_limit import client_ip_from_request
from app.models.auth import Role, User, UserPost, UserPreference, UserRole, UserSession
from app.models.organization import Post
from app.schemas.auth import PostSummary, RoleSummary, UserCreate, UserOut, UserUpdate
from app.schemas.common import PaginatedResponse
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/users", tags=["Users"])


def _serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        can_access_all_posts=user.can_access_all_posts,
        primary_post_id=user.primary_post_id,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        roles=[RoleSummary.model_validate(r) for r in user.roles],
        posts=[PostSummary.model_validate(p) for p in sorted(user.assigned_posts, key=lambda x: x.code)],
    )


@router.get("", response_model=PaginatedResponse[UserOut])
def list_users(
    search: str = Query(default=""),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _: CurrentUserContext = Depends(require_permissions("users:manage")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserOut]:
    stmt = select(User)
    if search.strip():
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            (User.username.ilike(like)) | (User.full_name.ilike(like)) | (User.email.ilike(like))
        )
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return PaginatedResponse(
        items=[_serialize_user(u) for u in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("users:manage")),
    db: Session = Depends(get_db),
) -> UserOut:
    if db.scalar(select(User).where((User.username == payload.username) | (User.email == payload.email))):
        raise HTTPException(status_code=409, detail="Username or email already exists")

    roles: List[Role] = db.scalars(select(Role).where(Role.code.in_(payload.role_codes))).all()
    if len(roles) != len(set(payload.role_codes)):
        raise HTTPException(status_code=400, detail="One or more specified roles do not exist")

    posts: List[Post] = []
    if payload.post_ids:
        posts = db.scalars(select(Post).where(Post.id.in_(payload.post_ids))).all()
        if len(posts) != len(set(payload.post_ids)):
            raise HTTPException(status_code=400, detail="One or more specified posts do not exist")

    user = User(
        username=payload.username.strip(),
        email=str(payload.email).lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=payload.is_active,
        can_access_all_posts=payload.can_access_all_posts,
        primary_post_id=payload.primary_post_id,
    )
    db.add(user)
    db.flush()

    for r in roles:
        db.add(UserRole(user_id=user.id, role_id=r.id))
    for p in posts:
        db.add(UserPost(user_id=user.id, post_id=p.id))
    db.add(UserPreference(user_id=user.id, language="en", default_post_id=payload.primary_post_id))

    record_audit_log(
        db,
        action="user.created",
        entity_type="user",
        entity_id=user.id,
        user_id=ctx.id,
        metadata={"username": user.username, "roles": payload.role_codes},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.put("/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("users:manage")),
    db: Session = Depends(get_db),
) -> UserOut:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.email is not None:
        dup = db.scalar(select(User).where(User.email == str(payload.email).lower(), User.id != user.id))
        if dup:
            raise HTTPException(status_code=409, detail="Email already in use")
        user.email = str(payload.email).lower()
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    if payload.is_active is not None:
        if user.id == ctx.id and not payload.is_active:
            raise HTTPException(status_code=400, detail="Administrators cannot deactivate their own account")
        user.is_active = payload.is_active
        if not payload.is_active:
            # Immediately revoke active sessions
            now = datetime.now(timezone.utc)
            for s in db.scalars(
                select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
            ).all():
                s.revoked_at = now
    if payload.can_access_all_posts is not None:
        user.can_access_all_posts = payload.can_access_all_posts
    if payload.primary_post_id is not None:
        user.primary_post_id = payload.primary_post_id

    if payload.role_codes is not None:
        roles = db.scalars(select(Role).where(Role.code.in_(payload.role_codes))).all()
        if len(roles) != len(set(payload.role_codes)):
            raise HTTPException(status_code=400, detail="One or more roles not found")
        db.query(UserRole).filter(UserRole.user_id == user.id).delete()
        for r in roles:
            db.add(UserRole(user_id=user.id, role_id=r.id))
        record_audit_log(
            db,
            action="user.permission_changed",
            entity_type="user",
            entity_id=user.id,
            user_id=ctx.id,
            metadata={"roles": payload.role_codes},
            ip_address=client_ip_from_request(request),
        )

    if payload.post_ids is not None:
        db.query(UserPost).filter(UserPost.user_id == user.id).delete()
        for pid in set(payload.post_ids):
            db.add(UserPost(user_id=user.id, post_id=pid))

    record_audit_log(
        db,
        action="user.updated",
        entity_type="user",
        entity_id=user.id,
        user_id=ctx.id,
        metadata={"is_active": user.is_active},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(user)
    return _serialize_user(user)
