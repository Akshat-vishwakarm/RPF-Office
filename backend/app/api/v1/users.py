"""Admin user and role management endpoints."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_client_ip, require_permission
from app.core.database import get_db
from app.core.security import hash_password
from app.models.auth import Role, User, UserSession
from app.models.mixins import utc_now
from app.models.register import Post
from app.schemas.admin import UserAdminOut, UserCreate, UserUpdate
from app.schemas.auth import RoleOut
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Users & Roles"])


@router.get("/roles", response_model=List[RoleOut])
def list_roles(
    _admin: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> List[RoleOut]:
    roles = db.scalars(select(Role).order_by(Role.code.asc())).all()
    return [RoleOut.model_validate(r, from_attributes=True) for r in roles]


@router.get("/users", response_model=List[UserAdminOut])
def list_users(
    _admin: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> List[UserAdminOut]:
    users = db.scalars(
        select(User)
        .options(selectinload(User.roles), selectinload(User.assigned_posts))
        .order_by(User.username.asc())
    ).all()
    return [UserAdminOut.model_validate(u, from_attributes=True) for u in users]


@router.post("/users", response_model=UserAdminOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    admin_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> UserAdminOut:
    username = payload.username.strip()
    if db.scalar(select(User).where(User.username == username)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")
    if db.scalar(select(User).where(User.email == payload.email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")

    roles = list(db.scalars(select(Role).where(Role.code.in_(payload.role_codes))).all())
    if len(roles) != len(set(payload.role_codes)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="One or more role codes are invalid")

    posts: List[Post] = []
    if payload.post_ids:
        posts = list(db.scalars(select(Post).where(Post.id.in_(payload.post_ids))).all())
        if len(posts) != len(set(payload.post_ids)):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="One or more post IDs are invalid")

    new_user = User(
        username=username,
        email=payload.email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=payload.is_active,
        can_access_all_posts=payload.can_access_all_posts,
        preferred_language=payload.preferred_language,
    )
    new_user.roles = roles
    new_user.assigned_posts = posts
    db.add(new_user)
    db.flush()

    record_audit_log(
        db,
        user_id=admin_user.id,
        action="user.created",
        details={"target_user": new_user.username, "roles": payload.role_codes},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(new_user)
    return UserAdminOut.model_validate(new_user, from_attributes=True)


@router.patch("/users/{user_id}", response_model=UserAdminOut)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    request: Request,
    admin_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> UserAdminOut:
    target = db.scalar(
        select(User)
        .options(selectinload(User.roles), selectinload(User.assigned_posts))
        .where(User.id == user_id)
    )
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()
    if payload.email is not None:
        dup = db.scalar(select(User).where(User.email == payload.email, User.id != user_id))
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use")
        target.email = payload.email
    if payload.password is not None:
        target.password_hash = hash_password(payload.password)
    if payload.can_access_all_posts is not None:
        target.can_access_all_posts = payload.can_access_all_posts
    if payload.preferred_language is not None:
        target.preferred_language = payload.preferred_language
    if payload.role_codes is not None:
        roles = list(db.scalars(select(Role).where(Role.code.in_(payload.role_codes))).all())
        if len(roles) != len(set(payload.role_codes)) or not roles:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role codes")
        target.roles = roles
    if payload.post_ids is not None:
        posts = list(db.scalars(select(Post).where(Post.id.in_(payload.post_ids))).all())
        if len(posts) != len(set(payload.post_ids)):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid post IDs")
        target.assigned_posts = posts
    if payload.is_active is not None:
        target.is_active = payload.is_active
        if not payload.is_active:
            db.execute(
                update(UserSession)
                .where(UserSession.user_id == target.id, UserSession.revoked_at.is_(None))
                .values(revoked_at=utc_now())
            )

    record_audit_log(
        db,
        user_id=admin_user.id,
        action="user.updated",
        details={"target_user": target.username, "is_active": target.is_active},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(target)
    return UserAdminOut.model_validate(target, from_attributes=True)
