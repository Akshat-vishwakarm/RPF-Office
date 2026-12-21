"""Staff and Rank management endpoints with contact redaction, soft deactivation, and history."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.absence import ExternalDeployment, LeaveRecord
from app.models.organization import DutyLocation, Post, Rank, Shift, Staff
from app.models.roster import Assignment, Roster
from app.schemas.common import PaginatedResponse
from app.schemas.organization import (
    RankCreate,
    RankOut,
    RankUpdate,
    StaffCreate,
    StaffDetailOut,
    StaffDutyHistoryItem,
    StaffLeaveHistoryItem,
    StaffOut,
    StaffUpdate,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/staff", tags=["Staff Management"])


def _serialize_staff(st: Staff, *, include_contact: bool) -> StaffOut:
    return StaffOut(
        id=st.id,
        employee_code=st.employee_code,
        full_name=st.full_name,
        rank_id=st.rank_id,
        rank_code=st.rank.code if st.rank else "",
        rank_name=st.rank.name if st.rank else "",
        post_id=st.post_id,
        post_code=st.post.code if st.post else "",
        post_name=st.post.name if st.post else "",
        status=st.status,
        phone=st.phone if include_contact else None,
        email=st.email if include_contact else None,
        emergency_contact=st.emergency_contact if include_contact else None,
        joining_date=st.joining_date,
        deactivated_at=st.deactivated_at,
        notes=st.notes,
        created_at=st.created_at,
        updated_at=st.updated_at,
    )


@router.get("/ranks", response_model=List[RankOut])
def list_ranks(
    include_inactive: bool = False,
    _: CurrentUserContext = Depends(require_permissions("staff:view")),
    db: Session = Depends(get_db),
) -> List[RankOut]:
    stmt = select(Rank)
    if not include_inactive:
        stmt = stmt.where(Rank.is_active.is_(True))
    rows = db.scalars(stmt.order_by(Rank.hierarchy_order.asc(), Rank.code.asc())).all()
    return [RankOut.model_validate(r) for r in rows]


@router.post("/ranks", response_model=RankOut, status_code=status.HTTP_201_CREATED)
def create_rank(
    payload: RankCreate,
    ctx: CurrentUserContext = Depends(require_permissions("staff:manage")),
    db: Session = Depends(get_db),
) -> RankOut:
    code = payload.code.strip().upper()
    if db.scalar(select(Rank).where(Rank.code == code)):
        raise HTTPException(status_code=409, detail=f"Rank '{code}' already exists")
    rank = Rank(
        code=code,
        name=payload.name.strip(),
        hierarchy_order=payload.hierarchy_order,
        is_active=payload.is_active,
    )
    db.add(rank)
    db.commit()
    db.refresh(rank)
    return RankOut.model_validate(rank)


@router.put("/ranks/{rank_id}", response_model=RankOut)
def update_rank(
    rank_id: uuid.UUID,
    payload: RankUpdate,
    _: CurrentUserContext = Depends(require_permissions("staff:manage")),
    db: Session = Depends(get_db),
) -> RankOut:
    rank = db.get(Rank, rank_id)
    if not rank:
        raise HTTPException(status_code=404, detail="Rank not found")
    if payload.name is not None:
        rank.name = payload.name.strip()
    if payload.hierarchy_order is not None:
        rank.hierarchy_order = payload.hierarchy_order
    if payload.is_active is not None:
        rank.is_active = payload.is_active
    db.commit()
    db.refresh(rank)
    return RankOut.model_validate(rank)


@router.get("", response_model=PaginatedResponse[StaffOut])
def list_staff(
    post_id: Optional[uuid.UUID] = Query(default=None),
    rank_id: Optional[uuid.UUID] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    ctx: CurrentUserContext = Depends(require_permissions("staff:view")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StaffOut]:
    stmt = select(Staff)
    if post_id:
        ensure_post_access(ctx, post_id)
        stmt = stmt.where(Staff.post_id == post_id)
    elif not (ctx.user.can_access_all_posts or "admin" in ctx.role_codes):
        if not ctx.post_ids:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        stmt = stmt.where(Staff.post_id.in_(ctx.post_ids))

    if rank_id:
        stmt = stmt.where(Staff.rank_id == rank_id)
    if status_filter:
        stmt = stmt.where(Staff.status == status_filter)
    if search.strip():
        like = f"%{search.strip()}%"
        stmt = stmt.where((Staff.full_name.ilike(like)) | (Staff.employee_code.ilike(like)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Staff.full_name.asc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    include_contact = ctx.has_permission("staff:view_contact")
    return PaginatedResponse(
        items=[_serialize_staff(s, include_contact=include_contact) for s in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=StaffOut, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("staff:manage")),
    db: Session = Depends(get_db),
) -> StaffOut:
    ensure_post_access(ctx, payload.post_id)
    emp_code = payload.employee_code.strip().upper()
    if db.scalar(select(Staff).where(Staff.employee_code == emp_code)):
        raise HTTPException(status_code=409, detail=f"Employee ID '{emp_code}' already exists")
    if not db.get(Rank, payload.rank_id):
        raise HTTPException(status_code=400, detail="Invalid rank_id")
    if not db.get(Post, payload.post_id):
        raise HTTPException(status_code=400, detail="Invalid post_id")

    st = Staff(
        employee_code=emp_code,
        full_name=payload.full_name.strip(),
        rank_id=payload.rank_id,
        post_id=payload.post_id,
        status=payload.status,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
        emergency_contact=payload.emergency_contact,
        joining_date=payload.joining_date,
        notes=payload.notes,
        deactivated_at=datetime.now(timezone.utc) if payload.status == "inactive" else None,
    )
    db.add(st)
    db.flush()

    record_audit_log(
        db,
        action="staff.created",
        entity_type="staff",
        entity_id=st.id,
        user_id=ctx.id,
        post_id=st.post_id,
        metadata={"employee_code": st.employee_code, "full_name": st.full_name},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(st)
    return _serialize_staff(st, include_contact=ctx.has_permission("staff:view_contact"))


@router.get("/{staff_id}", response_model=StaffDetailOut)
def get_staff_detail(
    staff_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(require_permissions("staff:view")),
    db: Session = Depends(get_db),
) -> StaffDetailOut:
    st = db.get(Staff, staff_id)
    if not st:
        raise HTTPException(status_code=404, detail="Employee not found")
    ensure_post_access(ctx, st.post_id)

    base = _serialize_staff(st, include_contact=ctx.has_permission("staff:view_contact"))

    duty_rows = db.execute(
        select(Assignment, Roster, Post, DutyLocation, Shift)
        .join(Roster, Assignment.roster_id == Roster.id)
        .join(Post, Assignment.post_id == Post.id)
        .join(DutyLocation, Assignment.duty_location_id == DutyLocation.id)
        .join(Shift, Assignment.shift_id == Shift.id)
        .where(Assignment.staff_id == st.id)
        .order_by(Assignment.roster_date.desc())
        .limit(100)
    ).all()
    duty_history = [
        StaffDutyHistoryItem(
            assignment_id=asn.id,
            roster_id=ros.id,
            roster_date=asn.roster_date,
            roster_status=ros.status,
            post_code=post.code,
            location_name=loc.name,
            shift_name=sh.name,
            shift_start=sh.start_time,
            shift_end=sh.end_time,
            notes=asn.notes,
        )
        for asn, ros, post, loc, sh in duty_rows
    ]

    leave_rows = db.scalars(
        select(LeaveRecord)
        .where(LeaveRecord.staff_id == st.id)
        .order_by(LeaveRecord.start_date.desc())
        .limit(100)
    ).all()
    leave_history = [
        StaffLeaveHistoryItem(
            id=lv.id,
            category=lv.category,
            custom_category_label=lv.custom_category_label,
            start_date=lv.start_date,
            end_date=lv.end_date,
            status=lv.status,
            reason=lv.reason,
            created_at=lv.created_at,
        )
        for lv in leave_rows
    ]

    ext_rows = db.scalars(
        select(ExternalDeployment)
        .where(ExternalDeployment.staff_id == st.id)
        .order_by(ExternalDeployment.start_date.desc())
        .limit(50)
    ).all()
    outstation_history = [
        {
            "id": str(ex.id),
            "assignment_type": ex.assignment_type,
            "destination": ex.destination,
            "start_date": str(ex.start_date),
            "end_date": str(ex.end_date),
            "status": ex.status,
            "reference_no": ex.reference_no,
            "remarks": ex.remarks,
        }
        for ex in ext_rows
    ]

    return StaffDetailOut(
        **base.model_dump(),
        duty_history=duty_history,
        leave_history=leave_history,
        outstation_history=outstation_history,
    )


@router.put("/{staff_id}", response_model=StaffOut)
def update_staff(
    staff_id: uuid.UUID,
    payload: StaffUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("staff:manage")),
    db: Session = Depends(get_db),
) -> StaffOut:
    st = db.get(Staff, staff_id)
    if not st:
        raise HTTPException(status_code=404, detail="Employee not found")
    ensure_post_access(ctx, st.post_id)

    if payload.post_id is not None:
        ensure_post_access(ctx, payload.post_id)
        st.post_id = payload.post_id
    if payload.rank_id is not None:
        if not db.get(Rank, payload.rank_id):
            raise HTTPException(status_code=400, detail="Invalid rank_id")
        st.rank_id = payload.rank_id
    if payload.full_name is not None:
        st.full_name = payload.full_name.strip()
    if payload.status is not None:
        st.status = payload.status
        st.deactivated_at = datetime.now(timezone.utc) if payload.status == "inactive" else None
    if payload.phone is not None:
        st.phone = payload.phone
    if payload.email is not None:
        st.email = str(payload.email)
    if payload.emergency_contact is not None:
        st.emergency_contact = payload.emergency_contact
    if payload.joining_date is not None:
        st.joining_date = payload.joining_date
    if payload.notes is not None:
        st.notes = payload.notes

    record_audit_log(
        db,
        action="staff.updated",
        entity_type="staff",
        entity_id=st.id,
        user_id=ctx.id,
        post_id=st.post_id,
        metadata={"employee_code": st.employee_code, "status": st.status},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(st)
    return _serialize_staff(st, include_contact=ctx.has_permission("staff:view_contact"))


@router.post("/{staff_id}/deactivate", response_model=StaffOut)
def deactivate_staff(
    staff_id: uuid.UUID,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("staff:manage")),
    db: Session = Depends(get_db),
) -> StaffOut:
    """Soft-deactivate an employee while preserving all historical duty and leave records."""
    st = db.get(Staff, staff_id)
    if not st:
        raise HTTPException(status_code=404, detail="Employee not found")
    ensure_post_access(ctx, st.post_id)

    st.status = "inactive"
    st.deactivated_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        action="staff.deactivated",
        entity_type="staff",
        entity_id=st.id,
        user_id=ctx.id,
        post_id=st.post_id,
        metadata={"employee_code": st.employee_code},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(st)
    return _serialize_staff(st, include_contact=ctx.has_permission("staff:view_contact"))


@router.post("/{staff_id}/activate", response_model=StaffOut)
def activate_staff(
    staff_id: uuid.UUID,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("staff:manage")),
    db: Session = Depends(get_db),
) -> StaffOut:
    st = db.get(Staff, staff_id)
    if not st:
        raise HTTPException(status_code=404, detail="Employee not found")
    ensure_post_access(ctx, st.post_id)

    st.status = "active"
    st.deactivated_at = None

    record_audit_log(
        db,
        action="staff.activated",
        entity_type="staff",
        entity_id=st.id,
        user_id=ctx.id,
        post_id=st.post_id,
        metadata={"employee_code": st.employee_code},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(st)
    return _serialize_staff(st, include_contact=ctx.has_permission("staff:view_contact"))
