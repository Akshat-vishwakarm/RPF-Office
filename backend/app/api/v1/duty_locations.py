"""Configurable duty location management endpoints."""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.organization import DutyLocation
from app.schemas.organization import DutyLocationCreate, DutyLocationOut, DutyLocationUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/duty-locations", tags=["Duty Locations"])


@router.get("", response_model=List[DutyLocationOut])
def list_duty_locations(
    post_id: Optional[uuid.UUID] = Query(default=None),
    include_inactive: bool = Query(default=False),
    ctx: CurrentUserContext = Depends(require_permissions("locations:view")),
    db: Session = Depends(get_db),
) -> List[DutyLocationOut]:
    stmt = select(DutyLocation)
    if post_id:
        ensure_post_access(ctx, post_id)
        stmt = stmt.where(DutyLocation.post_id == post_id)
    elif not (ctx.user.can_access_all_posts or "admin" in ctx.role_codes):
        if not ctx.post_ids:
            return []
        stmt = stmt.where(DutyLocation.post_id.in_(ctx.post_ids))

    if not include_inactive:
        stmt = stmt.where(DutyLocation.is_active.is_(True))

    rows = db.scalars(stmt.order_by(DutyLocation.sort_order.asc(), DutyLocation.name.asc())).all()
    return [DutyLocationOut.model_validate(r) for r in rows]


@router.post("", response_model=DutyLocationOut, status_code=status.HTTP_201_CREATED)
def create_duty_location(
    payload: DutyLocationCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("locations:manage")),
    db: Session = Depends(get_db),
) -> DutyLocationOut:
    ensure_post_access(ctx, payload.post_id)
    if db.scalar(
        select(DutyLocation).where(
            DutyLocation.post_id == payload.post_id,
            DutyLocation.name == payload.name.strip(),
        )
    ):
        raise HTTPException(status_code=409, detail="Duty location already exists for this post")

    loc = DutyLocation(
        post_id=payload.post_id,
        code=payload.code,
        name=payload.name.strip(),
        description=payload.description,
        default_required_staff=payload.default_required_staff,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    db.add(loc)
    db.flush()
    record_audit_log(
        db,
        action="location.created",
        entity_type="duty_location",
        entity_id=loc.id,
        user_id=ctx.id,
        post_id=loc.post_id,
        metadata={"name": loc.name},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(loc)
    return DutyLocationOut.model_validate(loc)


@router.put("/{location_id}", response_model=DutyLocationOut)
def update_duty_location(
    location_id: uuid.UUID,
    payload: DutyLocationUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("locations:manage")),
    db: Session = Depends(get_db),
) -> DutyLocationOut:
    loc = db.get(DutyLocation, location_id)
    if not loc:
        raise HTTPException(status_code=404, detail="Duty location not found")
    ensure_post_access(ctx, loc.post_id)

    for field in ("code", "name", "description", "default_required_staff", "sort_order", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(loc, field, val.strip() if isinstance(val, str) and field == "name" else val)

    record_audit_log(
        db,
        action="location.updated",
        entity_type="duty_location",
        entity_id=loc.id,
        user_id=ctx.id,
        post_id=loc.post_id,
        metadata={"name": loc.name, "is_active": loc.is_active},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(loc)
    return DutyLocationOut.model_validate(loc)
