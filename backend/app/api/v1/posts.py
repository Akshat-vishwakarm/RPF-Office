"""RPF Posts management endpoints."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.organization import Post
from app.schemas.organization import PostCreate, PostOut, PostUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/posts", tags=["RPF Posts"])


@router.get("", response_model=List[PostOut])
def list_posts(
    include_inactive: bool = False,
    ctx: CurrentUserContext = Depends(require_permissions("posts:view")),
    db: Session = Depends(get_db),
) -> List[PostOut]:
    stmt = select(Post)
    if not include_inactive:
        stmt = stmt.where(Post.is_active.is_(True))
    if not (ctx.user.can_access_all_posts or "admin" in ctx.role_codes):
        if not ctx.post_ids:
            return []
        stmt = stmt.where(Post.id.in_(ctx.post_ids))
    posts = db.scalars(stmt.order_by(Post.code.asc())).all()
    return [PostOut.model_validate(p) for p in posts]


@router.post("", response_model=PostOut, status_code=status.HTTP_201_CREATED)
def create_post(
    payload: PostCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("posts:manage")),
    db: Session = Depends(get_db),
) -> PostOut:
    code = payload.code.strip().upper()
    if db.scalar(select(Post).where(Post.code == code)):
        raise HTTPException(status_code=409, detail=f"Post code '{code}' already exists")

    post = Post(
        code=code,
        name=payload.name.strip(),
        division=payload.division,
        sanctioned_strength=payload.sanctioned_strength,
        address=payload.address,
        is_active=payload.is_active,
    )
    db.add(post)
    db.flush()
    record_audit_log(
        db,
        action="post.created",
        entity_type="post",
        entity_id=post.id,
        user_id=ctx.id,
        post_id=post.id,
        metadata={"code": post.code, "name": post.name},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(post)
    return PostOut.model_validate(post)


@router.put("/{post_id}", response_model=PostOut)
def update_post(
    post_id: uuid.UUID,
    payload: PostUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("posts:manage")),
    db: Session = Depends(get_db),
) -> PostOut:
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    for field in ("name", "division", "sanctioned_strength", "address", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(post, field, val)

    record_audit_log(
        db,
        action="post.updated",
        entity_type="post",
        entity_id=post.id,
        user_id=ctx.id,
        post_id=post.id,
        metadata={"code": post.code, "is_active": post.is_active},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(post)
    return PostOut.model_validate(post)
