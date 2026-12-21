"""Leave, Rest, Compensatory Rest, Sick, and Overstay management endpoints."""

import uuid
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.absence import LeaveRecord
from app.models.organization import Post, Staff
from app.schemas.absence import LeaveActionRequest, LeaveCreate, LeaveOut, LeaveUpdate
from app.schemas.common import PaginatedResponse
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/leave", tags=["Leave & Rest"])


def _serialize_leave(db: Session, lv: LeaveRecord) -> LeaveOut:
    st = db.get(Staff, lv.staff_id)
    post = db.get(Post, lv.post_id)
    return LeaveOut(
        id=lv.id,
        post_id=lv.post_id,
        post_code=post.code if post else "",
        staff_id=lv.staff_id,
        staff_code=st.employee_code if st else "",
        staff_name=st.full_name if st else "",
        rank_code=st.rank.code if st and st.rank else "",
        category=lv.category,
        custom_category_label=lv.custom_category_label,
        start_date=lv.start_date,
        end_date=lv.end_date,
        reason=lv.reason,
        status=lv.status,
        created_by=lv.created_by,
        approved_by=lv.approved_by,
        approved_at=lv.approved_at,
        rejection_reason=lv.rejection_reason,
        created_at=lv.created_at,
        updated_at=lv.updated_at,
    )


@router.get("", response_model=PaginatedResponse[LeaveOut])
def list_leave_records(
    post_id: Optional[uuid.UUID] = Query(default=None),
    staff_id: Optional[uuid.UUID] = Query(default=None),
    category: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=200),
    ctx: CurrentUserContext = Depends(require_permissions("leave:view")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LeaveOut]:
    stmt = select(LeaveRecord)
    if post_id:
        ensure_post_access(ctx, post_id)
        stmt = stmt.where(LeaveRecord.post_id == post_id)
    elif not (ctx.user.can_access_all_posts or "admin" in ctx.role_codes):
        if not ctx.post_ids:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        stmt = stmt.where(LeaveRecord.post_id.in_(ctx.post_ids))

    if staff_id:
        stmt = stmt.where(LeaveRecord.staff_id == staff_id)
    if category:
        stmt = stmt.where(LeaveRecord.category == category)
    if status_filter:
        stmt = stmt.where(LeaveRecord.status == status_filter)
    if from_date:
        stmt = stmt.where(LeaveRecord.end_date >= from_date)
    if to_date:
        stmt = stmt.where(LeaveRecord.start_date <= to_date)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(LeaveRecord.start_date.desc(), LeaveRecord.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedResponse(
        items=[_serialize_leave(db, lv) for lv in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=LeaveOut, status_code=status.HTTP_201_CREATED)
def create_leave_record(
    payload: LeaveCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("leave:create")),
    db: Session = Depends(get_db),
) -> LeaveOut:
    ensure_post_access(ctx, payload.post_id)
    staff = db.get(Staff, payload.staff_id)
    if not staff or staff.post_id != payload.post_id:
        raise HTTPException(status_code=400, detail="Selected staff does not belong to this post")

    # Prevent duplicate overlapping active/pending leave for same staff
    overlap = db.scalar(
        select(LeaveRecord).where(
            LeaveRecord.staff_id == payload.staff_id,
            LeaveRecord.status.in_(["pending", "approved"]),
            LeaveRecord.start_date <= payload.end_date,
            LeaveRecord.end_date >= payload.start_date,
        )
    )
    if overlap:
        raise HTTPException(
            status_code=409,
            detail=f"Staff already has a {overlap.status} {overlap.category} record overlapping {overlap.start_date} to {overlap.end_date}",
        )

    can_auto_approve = payload.auto_approve and ctx.has_permission("leave:approve")
    lv = LeaveRecord(
        post_id=payload.post_id,
        staff_id=payload.staff_id,
        category=payload.category,
        custom_category_label=payload.custom_category_label,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason=payload.reason,
        status="approved" if can_auto_approve else "pending",
        created_by=ctx.id,
        approved_by=ctx.id if can_auto_approve else None,
        approved_at=datetime.now(timezone.utc) if can_auto_approve else None,
    )
    db.add(lv)
    db.flush()

    record_audit_log(
        db,
        action="leave.created",
        entity_type="leave_record",
        entity_id=lv.id,
        user_id=ctx.id,
        post_id=lv.post_id,
        metadata={"category": lv.category, "status": lv.status, "staff_id": str(lv.staff_id)},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(lv)
    return _serialize_leave(db, lv)


@router.put("/{leave_id}", response_model=LeaveOut)
def update_leave_record(
    leave_id: uuid.UUID,
    payload: LeaveUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("leave:create")),
    db: Session = Depends(get_db),
) -> LeaveOut:
    lv = db.get(LeaveRecord, leave_id)
    if not lv:
        raise HTTPException(status_code=404, detail="Leave record not found")
    ensure_post_access(ctx, lv.post_id)
    if lv.status != "pending":
        raise HTTPException(status_code=409, detail="Only pending leave records can be edited")

    if payload.category is not None:
        lv.category = payload.category
    if payload.custom_category_label is not None:
        lv.custom_category_label = payload.custom_category_label
    if payload.start_date is not None:
        lv.start_date = payload.start_date
    if payload.end_date is not None:
        lv.end_date = payload.end_date
    if lv.end_date < lv.start_date:
        raise HTTPException(status_code=400, detail="end_date cannot be earlier than start_date")
    if payload.reason is not None:
        lv.reason = payload.reason

    record_audit_log(
        db,
        action="leave.updated",
        entity_type="leave_record",
        entity_id=lv.id,
        user_id=ctx.id,
        post_id=lv.post_id,
        metadata={"category": lv.category},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(lv)
    return _serialize_leave(db, lv)


@router.post("/{leave_id}/approve", response_model=LeaveOut)
def approve_leave_record(
    leave_id: uuid.UUID,
    payload: LeaveActionRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("leave:approve")),
    db: Session = Depends(get_db),
) -> LeaveOut:
    lv = db.get(LeaveRecord, leave_id)
    if not lv:
        raise HTTPException(status_code=404, detail="Leave record not found")
    ensure_post_access(ctx, lv.post_id)
    if lv.status != "pending":
        raise HTTPException(status_code=409, detail=f"Cannot approve record in '{lv.status}' status")

    lv.status = "approved"
    lv.approved_by = ctx.id
    lv.approved_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        action="leave.approved",
        entity_type="leave_record",
        entity_id=lv.id,
        user_id=ctx.id,
        post_id=lv.post_id,
        metadata={"category": lv.category, "remarks": payload.remarks},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(lv)
    return _serialize_leave(db, lv)


@router.post("/{leave_id}/reject", response_model=LeaveOut)
def reject_leave_record(
    leave_id: uuid.UUID,
    payload: LeaveActionRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("leave:approve")),
    db: Session = Depends(get_db),
) -> LeaveOut:
    lv = db.get(LeaveRecord, leave_id)
    if not lv:
        raise HTTPException(status_code=404, detail="Leave record not found")
    ensure_post_access(ctx, lv.post_id)
    if lv.status != "pending":
        raise HTTPException(status_code=409, detail=f"Cannot reject record in '{lv.status}' status")

    lv.status = "rejected"
    lv.approved_by = ctx.id
    lv.approved_at = datetime.now(timezone.utc)
    lv.rejection_reason = payload.remarks

    record_audit_log(
        db,
        action="leave.rejected",
        entity_type="leave_record",
        entity_id=lv.id,
        user_id=ctx.id,
        post_id=lv.post_id,
        metadata={"category": lv.category, "remarks": payload.remarks},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(lv)
    return _serialize_leave(db, lv)


@router.post("/{leave_id}/cancel", response_model=LeaveOut)
def cancel_leave_record(
    leave_id: uuid.UUID,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("leave:create")),
    db: Session = Depends(get_db),
) -> LeaveOut:
    lv = db.get(LeaveRecord, leave_id)
    if not lv:
        raise HTTPException(status_code=404, detail="Leave record not found")
    ensure_post_access(ctx, lv.post_id)
    if lv.status == "cancelled":
        return _serialize_leave(db, lv)
    if lv.status == "approved" and not ctx.has_permission("leave:approve"):
        raise HTTPException(status_code=403, detail="Only approvers may cancel approved leave records")

    lv.status = "cancelled"
    record_audit_log(
        db,
        action="leave.cancelled",
        entity_type="leave_record",
        entity_id=lv.id,
        user_id=ctx.id,
        post_id=lv.post_id,
        metadata={"category": lv.category},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(lv)
    return _serialize_leave(db, lv)
