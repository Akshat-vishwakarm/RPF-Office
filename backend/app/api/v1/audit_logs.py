"""Post-scoped immutable audit log retrieval endpoints."""

import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import assert_post_access, get_accessible_posts, require_permission
from app.core.database import get_db
from app.models.auth import User
from app.models.register import AuditLog, Post
from app.schemas.admin import AuditLogOut

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@router.get("", response_model=List[AuditLogOut])
def list_audit_logs(
    post_id: Optional[uuid.UUID] = Query(default=None),
    action: Optional[str] = Query(default=None, max_length=80),
    limit: int = Query(default=100, ge=1, le=300),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_permission("audit.view")),
    db: Session = Depends(get_db),
) -> List[AuditLogOut]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if not user.can_access_all_posts:
        allowed_post_ids = [p.id for p in get_accessible_posts(db, user)]
        stmt = stmt.where(AuditLog.post_id.in_(allowed_post_ids))
    if post_id is not None:
        assert_post_access(db, user, post_id)
        stmt = stmt.where(AuditLog.post_id == post_id)
    if action and action.strip():
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))

    logs = db.scalars(stmt.offset(offset).limit(limit)).all()

    user_ids = {log.user_id for log in logs if log.user_id is not None}
    post_ids = {log.post_id for log in logs if log.post_id is not None}

    user_map: Dict[uuid.UUID, str] = {}
    if user_ids:
        for u in db.scalars(select(User).where(User.id.in_(user_ids))).all():
            user_map[u.id] = u.username

    post_map: Dict[uuid.UUID, str] = {}
    if post_ids:
        for p in db.scalars(select(Post).where(Post.id.in_(post_ids))).all():
            post_map[p.id] = p.code

    return [
        AuditLogOut(
            id=log.id,
            user_id=log.user_id,
            actor_username=user_map.get(log.user_id) if log.user_id else None,
            post_id=log.post_id,
            post_code=post_map.get(log.post_id) if log.post_id else None,
            sheet_id=log.sheet_id,
            action=log.action,
            details_json=log.details_json,
            ip_address=log.ip_address,
            created_at=log.created_at,
        )
        for log in logs
    ]
