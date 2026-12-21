"""Role and permission administration endpoints."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.auth import Permission, Role, RolePermission
from app.schemas.auth import PermissionOut, RoleDetailOut, RolePermissionUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/roles", tags=["Roles & Permissions"])


@router.get("", response_model=List[RoleDetailOut])
def list_roles(
    _: CurrentUserContext = Depends(require_permissions("users:manage")),
    db: Session = Depends(get_db),
) -> List[RoleDetailOut]:
    roles = db.scalars(select(Role).order_by(Role.code.asc())).all()
    return [RoleDetailOut.model_validate(r) for r in roles]


@router.get("/permissions", response_model=List[PermissionOut])
def list_permissions(
    _: CurrentUserContext = Depends(require_permissions("users:manage")),
    db: Session = Depends(get_db),
) -> List[PermissionOut]:
    perms = db.scalars(select(Permission).order_by(Permission.module.asc(), Permission.code.asc())).all()
    return [PermissionOut.model_validate(p) for p in perms]


@router.put("/{role_id}", response_model=RoleDetailOut)
def update_role_permissions(
    role_id: uuid.UUID,
    payload: RolePermissionUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("roles:manage")),
    db: Session = Depends(get_db),
) -> RoleDetailOut:
    role = db.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    perms = db.scalars(select(Permission).where(Permission.code.in_(payload.permission_codes))).all()
    if len(perms) != len(set(payload.permission_codes)):
        raise HTTPException(status_code=400, detail="Invalid permission code supplied")

    if payload.name is not None:
        role.name = payload.name
    if payload.description is not None:
        role.description = payload.description

    db.query(RolePermission).filter(RolePermission.role_id == role.id).delete()
    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id))

    record_audit_log(
        db,
        action="role.permissions_updated",
        entity_type="role",
        entity_id=role.id,
        user_id=ctx.id,
        metadata={"role_code": role.code, "permissions": payload.permission_codes},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(role)
    return RoleDetailOut.model_validate(role)
