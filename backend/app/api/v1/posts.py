"""RPF Post configuration and post-scoped listing endpoints."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    get_accessible_posts,
    get_client_ip,
    get_current_user,
    require_permission,
)
from app.core.database import get_db
from app.models.auth import User
from app.models.register import Post
from app.schemas.admin import PostCreate, PostOut, PostUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/posts", tags=["Posts"])


@router.get("", response_model=List[PostOut])
def list_posts(
    active_only: bool = Query(default=False),
    user: User = Depends(require_permission("posts.view")),
    db: Session = Depends(get_db),
) -> List[PostOut]:
    posts = get_accessible_posts(db, user, active_only=active_only)
    return [PostOut.model_validate(p, from_attributes=True) for p in posts]


@router.post("", response_model=PostOut, status_code=status.HTTP_201_CREATED)
def create_post(
    payload: PostCreate,
    request: Request,
    admin_user: User = Depends(require_permission("posts.manage")),
    db: Session = Depends(get_db),
) -> PostOut:
    code = payload.code.strip().upper()
    existing = db.scalar(select(Post).where(Post.code == code))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Post with code '{code}' already exists.",
        )

    post = Post(
        code=code,
        name=payload.name.strip().upper(),
        office_designation=payload.office_designation.strip(),
        is_active=payload.is_active,
    )
    db.add(post)
    db.flush()
    record_audit_log(
        db,
        user_id=admin_user.id,
        post_id=post.id,
        action="post.created",
        details={"code": post.code, "name": post.name},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(post)
    return PostOut.model_validate(post, from_attributes=True)


@router.patch("/{post_id}", response_model=PostOut)
def update_post(
    post_id: uuid.UUID,
    payload: PostUpdate,
    request: Request,
    admin_user: User = Depends(require_permission("posts.manage")),
    db: Session = Depends(get_db),
) -> PostOut:
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    if payload.name is not None:
        post.name = payload.name.strip().upper()
    if payload.office_designation is not None:
        post.office_designation = payload.office_designation.strip()
    if payload.is_active is not None:
        post.is_active = payload.is_active

    record_audit_log(
        db,
        user_id=admin_user.id,
        post_id=post.id,
        action="post.updated",
        details={"code": post.code, "is_active": post.is_active},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(post)
    return PostOut.model_validate(post, from_attributes=True)
