"""Read-only administrative audit log endpoints."""

import uuid
from datetime import date, datetime, time, timezone
from typing import Dict, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.models.auth import User
from app.models.organization import Post
from app.models.system import AuditLog
from app.schemas.common import PaginatedResponse
from app.schemas.system import AuditLogOut

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@router.get("", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    post_id: Optional[uuid.UUID] = Query(default=None),
    action: Optional[str] = Query(default=None),
    entity_type: Optional[str] = Query(default=None),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permissions("audit:view")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogOut]:
    stmt = select(AuditLog)
    if post_id:
        ensure_post_access(ctx, post_id)
        stmt = stmt.where(AuditLog.post_id == post_id)
    elif not (ctx.user.can_access_all_posts or "admin" in ctx.role_codes):
        if not ctx.post_ids:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        stmt = stmt.where(AuditLog.post_id.in_(ctx.post_ids))

    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type.strip())
    if from_date:
        stmt = stmt.where(AuditLog.created_at >= datetime.combine(from_date, time.min, tzinfo=timezone.utc))
    if to_date:
        stmt = stmt.where(AuditLog.created_at <= datetime.combine(to_date, time.max, tzinfo=timezone.utc))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()

    user_ids = {r.user_id for r in rows if r.user_id}
    post_ids = {r.post_id for r in rows if r.post_id}
    users_by_id: Dict[uuid.UUID, User] = {
        u.id: u for u in (db.scalars(select(User).where(User.id.in_(user_ids))).all() if user_ids else [])
    }
    posts_by_id: Dict[uuid.UUID, Post] = {
        p.id: p for p in (db.scalars(select(Post).where(Post.id.in_(post_ids))).all() if post_ids else [])
    }

    items = [
        AuditLogOut(
            id=r.id,
            user_id=r.user_id,
            username=users_by_id[r.user_id].username if r.user_id in users_by_id else None,
            user_full_name=users_by_id[r.user_id].full_name if r.user_id in users_by_id else None,
            post_id=r.post_id,
            post_code=posts_by_id[r.post_id].code if r.post_id in posts_by_id else None,
            action=r.action,
            entity_type=r.entity_type,
            entity_id=r.entity_id,
            metadata_json=r.metadata_json,
            ip_address=r.ip_address,
            created_at=r.created_at,
        )
        for r in rows
    ]
    return PaginatedResponse(items=items, total=int(total), page=page, page_size=page_size)
