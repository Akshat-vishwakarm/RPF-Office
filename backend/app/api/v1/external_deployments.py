"""Outstation and special external duty deployment endpoints."""

import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.absence import ExternalDeployment
from app.models.organization import Post, Staff
from app.schemas.absence import (
    ExternalDeploymentCreate,
    ExternalDeploymentOut,
    ExternalDeploymentUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/external-deployments", tags=["Outstation Duties"])


def _serialize_ext(db: Session, ext: ExternalDeployment) -> ExternalDeploymentOut:
    st = db.get(Staff, ext.staff_id)
    post = db.get(Post, ext.post_id)
    return ExternalDeploymentOut(
        id=ext.id,
        post_id=ext.post_id,
        post_code=post.code if post else "",
        staff_id=ext.staff_id,
        staff_code=st.employee_code if st else "",
        staff_name=st.full_name if st else "",
        rank_code=st.rank.code if st and st.rank else "",
        assignment_type=ext.assignment_type,
        destination=ext.destination,
        start_date=ext.start_date,
        end_date=ext.end_date,
        reference_no=ext.reference_no,
        status=ext.status,
        remarks=ext.remarks,
        created_by=ext.created_by,
        created_at=ext.created_at,
        updated_at=ext.updated_at,
    )


@router.get("", response_model=PaginatedResponse[ExternalDeploymentOut])
def list_external_deployments(
    post_id: Optional[uuid.UUID] = Query(default=None),
    staff_id: Optional[uuid.UUID] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=200),
    ctx: CurrentUserContext = Depends(require_permissions("outstation:view")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ExternalDeploymentOut]:
    stmt = select(ExternalDeployment)
    if post_id:
        ensure_post_access(ctx, post_id)
        stmt = stmt.where(ExternalDeployment.post_id == post_id)
    elif not (ctx.user.can_access_all_posts or "admin" in ctx.role_codes):
        if not ctx.post_ids:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        stmt = stmt.where(ExternalDeployment.post_id.in_(ctx.post_ids))

    if staff_id:
        stmt = stmt.where(ExternalDeployment.staff_id == staff_id)
    if status_filter:
        stmt = stmt.where(ExternalDeployment.status == status_filter)
    if from_date:
        stmt = stmt.where(ExternalDeployment.end_date >= from_date)
    if to_date:
        stmt = stmt.where(ExternalDeployment.start_date <= to_date)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(ExternalDeployment.start_date.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedResponse(
        items=[_serialize_ext(db, ex) for ex in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=ExternalDeploymentOut, status_code=status.HTTP_201_CREATED)
def create_external_deployment(
    payload: ExternalDeploymentCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("outstation:manage")),
    db: Session = Depends(get_db),
) -> ExternalDeploymentOut:
    ensure_post_access(ctx, payload.post_id)
    staff = db.get(Staff, payload.staff_id)
    if not staff or staff.post_id != payload.post_id:
        raise HTTPException(status_code=400, detail="Selected staff does not belong to this post")

    ext = ExternalDeployment(
        post_id=payload.post_id,
        staff_id=payload.staff_id,
        assignment_type=payload.assignment_type,
        destination=payload.destination.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        reference_no=payload.reference_no,
        status=payload.status,
        remarks=payload.remarks,
        created_by=ctx.id,
    )
    db.add(ext)
    db.flush()
    record_audit_log(
        db,
        action="outstation.created",
        entity_type="external_deployment",
        entity_id=ext.id,
        user_id=ctx.id,
        post_id=ext.post_id,
        metadata={"destination": ext.destination, "assignment_type": ext.assignment_type},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(ext)
    return _serialize_ext(db, ext)


@router.put("/{deployment_id}", response_model=ExternalDeploymentOut)
def update_external_deployment(
    deployment_id: uuid.UUID,
    payload: ExternalDeploymentUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("outstation:manage")),
    db: Session = Depends(get_db),
) -> ExternalDeploymentOut:
    ext = db.get(ExternalDeployment, deployment_id)
    if not ext:
        raise HTTPException(status_code=404, detail="Outstation deployment not found")
    ensure_post_access(ctx, ext.post_id)

    for field in ("assignment_type", "destination", "start_date", "end_date", "reference_no", "status", "remarks"):
        val = getattr(payload, field)
        if val is not None:
            setattr(ext, field, val.strip() if isinstance(val, str) and field == "destination" else val)
    if ext.end_date < ext.start_date:
        raise HTTPException(status_code=400, detail="end_date cannot be earlier than start_date")

    record_audit_log(
        db,
        action="outstation.updated",
        entity_type="external_deployment",
        entity_id=ext.id,
        user_id=ctx.id,
        post_id=ext.post_id,
        metadata={"status": ext.status, "destination": ext.destination},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(ext)
    return _serialize_ext(db, ext)
