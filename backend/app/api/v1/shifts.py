"""Configurable shift management endpoints supporting midnight-crossing shifts."""

import uuid
from datetime import datetime, time, timedelta
from typing import List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.organization import Shift
from app.schemas.organization import ShiftCreate, ShiftOut, ShiftUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/shifts", tags=["Shift Management"])


def _compute_shift_timing(start_t: time, end_t: time) -> Tuple[bool, int]:
    base_day = datetime(2026, 1, 1)
    start_dt = datetime.combine(base_day.date(), start_t)
    crosses = end_t <= start_t
    end_dt = datetime.combine(base_day.date() + timedelta(days=1 if crosses else 0), end_t)
    duration_minutes = int((end_dt - start_dt).total_seconds() // 60)
    if duration_minutes <= 0 or duration_minutes > 1440:
        raise HTTPException(status_code=400, detail="Shift duration must be between 1 and 1440 minutes")
    return crosses, duration_minutes


@router.get("", response_model=List[ShiftOut])
def list_shifts(
    post_id: Optional[uuid.UUID] = Query(default=None),
    include_inactive: bool = Query(default=False),
    ctx: CurrentUserContext = Depends(require_permissions("shifts:view")),
    db: Session = Depends(get_db),
) -> List[ShiftOut]:
    stmt = select(Shift)
    if post_id:
        ensure_post_access(ctx, post_id)
        stmt = stmt.where(Shift.post_id == post_id)
    elif not (ctx.user.can_access_all_posts or "admin" in ctx.role_codes):
        if not ctx.post_ids:
            return []
        stmt = stmt.where(Shift.post_id.in_(ctx.post_ids))

    if not include_inactive:
        stmt = stmt.where(Shift.is_active.is_(True))

    rows = db.scalars(stmt.order_by(Shift.sort_order.asc(), Shift.start_time.asc())).all()
    return [ShiftOut.model_validate(r) for r in rows]


@router.post("", response_model=ShiftOut, status_code=status.HTTP_201_CREATED)
def create_shift(
    payload: ShiftCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("shifts:manage")),
    db: Session = Depends(get_db),
) -> ShiftOut:
    ensure_post_access(ctx, payload.post_id)
    code = payload.code.strip().upper()
    if db.scalar(select(Shift).where(Shift.post_id == payload.post_id, Shift.code == code)):
        raise HTTPException(status_code=409, detail=f"Shift code '{code}' already exists for this post")

    crosses, duration_minutes = _compute_shift_timing(payload.start_time, payload.end_time)
    shift = Shift(
        post_id=payload.post_id,
        code=code,
        name=payload.name.strip(),
        start_time=payload.start_time,
        end_time=payload.end_time,
        crosses_midnight=crosses,
        duration_minutes=duration_minutes,
        min_rest_hours=payload.min_rest_hours,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    db.add(shift)
    db.flush()
    record_audit_log(
        db,
        action="shift.created",
        entity_type="shift",
        entity_id=shift.id,
        user_id=ctx.id,
        post_id=shift.post_id,
        metadata={"code": shift.code, "crosses_midnight": crosses, "duration_minutes": duration_minutes},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(shift)
    return ShiftOut.model_validate(shift)


@router.put("/{shift_id}", response_model=ShiftOut)
def update_shift(
    shift_id: uuid.UUID,
    payload: ShiftUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("shifts:manage")),
    db: Session = Depends(get_db),
) -> ShiftOut:
    shift = db.get(Shift, shift_id)
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    ensure_post_access(ctx, shift.post_id)

    if payload.name is not None:
        shift.name = payload.name.strip()
    if payload.start_time is not None:
        shift.start_time = payload.start_time
    if payload.end_time is not None:
        shift.end_time = payload.end_time
    if payload.start_time is not None or payload.end_time is not None:
        crosses, duration_minutes = _compute_shift_timing(shift.start_time, shift.end_time)
        shift.crosses_midnight = crosses
        shift.duration_minutes = duration_minutes
    if payload.min_rest_hours is not None:
        shift.min_rest_hours = payload.min_rest_hours
    if payload.sort_order is not None:
        shift.sort_order = payload.sort_order
    if payload.is_active is not None:
        shift.is_active = payload.is_active

    record_audit_log(
        db,
        action="shift.updated",
        entity_type="shift",
        entity_id=shift.id,
        user_id=ctx.id,
        post_id=shift.post_id,
        metadata={"code": shift.code, "is_active": shift.is_active},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(shift)
    return ShiftOut.model_validate(shift)
