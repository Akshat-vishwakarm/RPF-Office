"""Audit logging service for RPF Desk."""

import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.register import AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    user_id: Optional[uuid.UUID] = None,
    post_id: Optional[uuid.UUID] = None,
    sheet_id: Optional[uuid.UUID] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Append an immutable audit log entry to the current database transaction."""
    entry = AuditLog(
        user_id=user_id,
        post_id=post_id,
        sheet_id=sheet_id,
        action=action,
        details_json=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
