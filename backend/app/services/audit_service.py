"""Append-only administrative audit logging service."""

import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.system import AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[str | uuid.UUID] = None,
    user_id: Optional[uuid.UUID] = None,
    post_id: Optional[uuid.UUID] = None,
    metadata: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Persist an immutable audit log entry within the current transaction."""
    entry = AuditLog(
        user_id=user_id,
        post_id=post_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        metadata_json=metadata or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
