"""Live database-driven administrative dashboard aggregation endpoint."""

import uuid
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.models import (
    Assignment,
    AuditLog,
    DutyLocation,
    ExternalDeployment,
    LeaveRecord,
    Post,
    Rank,
    Roster,
    Shift,
    Staff,
    User,
)
from app.schemas.system import DashboardOut, DashboardSummaryCards, ShiftSummaryItem

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardOut)
def get_dashboard(
    summary_date: Optional[date] = Query(default=None),
    post_id: Optional[uuid.UUID] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permissions("dashboard:view")),
    db: Session = Depends(get_db),
) -> DashboardOut:
    target_date = summary_date or date.today()

    if post_id:
        ensure_post_access(ctx, post_id)
        allowed_post_ids = [post_id]
    elif ctx.user.can_access_all_posts or "admin" in ctx.role_codes:
        allowed_post_ids = db.scalars(select(Post.id).where(Post.is_active.is_(True))).all()
    else:
        allowed_post_ids = list(ctx.post_ids)

    if not allowed_post_ids:
        return DashboardOut(
            summary_date=target_date,
            post_id=post_id,
            cards=DashboardSummaryCards(
                total_sanctioned_staff=0,
                total_active_employees=0,
                present_staff=0,
                staff_on_leave=0,
                staff_on_rest=0,
                sick_staff=0,
                staff_on_outstation=0,
                unassigned_duty_positions=0,
                deployment_completion_pct=0.0,
            ),
            shift_summaries=[],
            upcoming_leave=[],
            pending_roster_approvals=[],
            recent_activity=[],
            strength_by_rank=[],
        )

    total_sanctioned = (
        db.scalar(
            select(func.coalesce(func.sum(Post.sanctioned_strength), 0)).where(
                Post.id.in_(allowed_post_ids), Post.is_active.is_(True)
            )
        )
        or 0
    )
    total_active = (
        db.scalar(
            select(func.count(Staff.id)).where(
                Staff.post_id.in_(allowed_post_ids), Staff.status == "active"
            )
        )
        or 0
    )

    on_leave_cnt = (
        db.scalar(
            select(func.count(func.distinct(LeaveRecord.staff_id))).where(
                LeaveRecord.post_id.in_(allowed_post_ids),
                LeaveRecord.status == "approved",
                LeaveRecord.category.in_(["CL", "EL", "ML", "OTHER"]),
                LeaveRecord.start_date <= target_date,
                LeaveRecord.end_date >= target_date,
            )
        )
        or 0
    )
    on_rest_cnt = (
        db.scalar(
            select(func.count(func.distinct(LeaveRecord.staff_id))).where(
                LeaveRecord.post_id.in_(allowed_post_ids),
                LeaveRecord.status == "approved",
                LeaveRecord.category.in_(["R", "CR"]),
                LeaveRecord.start_date <= target_date,
                LeaveRecord.end_date >= target_date,
            )
        )
        or 0
    )
    sick_cnt = (
        db.scalar(
            select(func.count(func.distinct(LeaveRecord.staff_id))).where(
                LeaveRecord.post_id.in_(allowed_post_ids),
                LeaveRecord.status == "approved",
                LeaveRecord.category.in_(["SICK", "OVERSTAY"]),
                LeaveRecord.start_date <= target_date,
                LeaveRecord.end_date >= target_date,
            )
        )
        or 0
    )
    outstation_cnt = (
        db.scalar(
            select(func.count(func.distinct(ExternalDeployment.staff_id))).where(
                ExternalDeployment.post_id.in_(allowed_post_ids),
                ExternalDeployment.status.in_(["scheduled", "active"]),
                ExternalDeployment.start_date <= target_date,
                ExternalDeployment.end_date >= target_date,
            )
        )
        or 0
    )

    absent_total = int(on_leave_cnt) + int(on_rest_cnt) + int(sick_cnt) + int(outstation_cnt)
    present_staff = max(0, int(total_active) - absent_total)

    # Shift summaries and unassigned duty positions
    active_locations_req = (
        db.scalar(
            select(func.coalesce(func.sum(DutyLocation.default_required_staff), 0)).where(
                DutyLocation.post_id.in_(allowed_post_ids),
                DutyLocation.is_active.is_(True),
            )
        )
        or 0
    )

    active_shifts = db.scalars(
        select(Shift)
        .where(Shift.post_id.in_(allowed_post_ids), Shift.is_active.is_(True))
        .order_by(Shift.sort_order.asc(), Shift.start_time.asc())
    ).all()

    shift_summaries = []
    total_required_positions = 0
    total_filled_positions = 0

    for sh in active_shifts:
        post_req = (
            db.scalar(
                select(func.coalesce(func.sum(DutyLocation.default_required_staff), 0)).where(
                    DutyLocation.post_id == sh.post_id,
                    DutyLocation.is_active.is_(True),
                )
            )
            or 0
        )
        assigned_cnt = (
            db.scalar(
                select(func.count(Assignment.id))
                .join(Roster, Assignment.roster_id == Roster.id)
                .where(
                    Assignment.shift_id == sh.id,
                    Assignment.roster_date == target_date,
                    Roster.status != "archived",
                )
            )
            or 0
        )
        total_required_positions += int(post_req)
        total_filled_positions += min(int(assigned_cnt), int(post_req))
        shift_summaries.append(
            ShiftSummaryItem(
                shift_id=sh.id,
                shift_code=sh.code,
                shift_name=sh.name,
                start_time=sh.start_time.strftime("%H:%M"),
                end_time=sh.end_time.strftime("%H:%M"),
                assigned_count=int(assigned_cnt),
                required_positions=int(post_req),
            )
        )

    if not active_shifts:
        total_required_positions = int(active_locations_req)

    unassigned_positions = max(0, total_required_positions - total_filled_positions)
    completion_pct = (
        round((total_filled_positions / total_required_positions) * 100.0, 1)
        if total_required_positions > 0
        else 0.0
    )

    # Upcoming leave (next 7 days, approved or pending)
    upcoming_rows = db.execute(
        select(LeaveRecord, Staff, Rank, Post)
        .join(Staff, LeaveRecord.staff_id == Staff.id)
        .join(Rank, Staff.rank_id == Rank.id)
        .join(Post, LeaveRecord.post_id == Post.id)
        .where(
            LeaveRecord.post_id.in_(allowed_post_ids),
            LeaveRecord.status.in_(["approved", "pending"]),
            LeaveRecord.end_date >= target_date,
            LeaveRecord.start_date <= target_date + timedelta(days=7),
        )
        .order_by(LeaveRecord.start_date.asc())
        .limit(8)
    ).all()
    upcoming_leave = [
        {
            "id": str(lv.id),
            "staff_name": st.full_name,
            "staff_code": st.employee_code,
            "rank_code": rk.code,
            "post_code": p.code,
            "category": lv.category,
            "start_date": str(lv.start_date),
            "end_date": str(lv.end_date),
            "status": lv.status,
        }
        for lv, st, rk, p in upcoming_rows
    ]

    # Pending roster approvals
    pending_rows = db.execute(
        select(Roster, Post)
        .join(Post, Roster.post_id == Post.id)
        .where(
            Roster.post_id.in_(allowed_post_ids),
            Roster.status.in_(["submitted", "approved"]),
        )
        .order_by(Roster.roster_date.desc())
        .limit(8)
    ).all()
    pending_roster_approvals = [
        {
            "id": str(ros.id),
            "post_code": p.code,
            "post_name": p.name,
            "roster_date": str(ros.roster_date),
            "status": ros.status,
            "version": ros.version,
        }
        for ros, p in pending_rows
    ]

    # Recent activity (visible only if audit:view or own post updates)
    audit_stmt = (
        select(AuditLog, User)
        .outerjoin(User, AuditLog.user_id == User.id)
        .where((AuditLog.post_id.in_(allowed_post_ids)) | (AuditLog.post_id.is_(None)))
        .order_by(AuditLog.created_at.desc())
        .limit(8)
    )
    recent_activity = [
        {
            "id": str(a.id),
            "action": a.action,
            "entity_type": a.entity_type,
            "actor_name": u.full_name if u else "System",
            "created_at": a.created_at.isoformat(),
        }
        for a, u in db.execute(audit_stmt).all()
    ]

    # Staff strength chart by rank
    rank_counts = db.execute(
        select(Rank.code, Rank.name, func.count(Staff.id))
        .join(Staff, Staff.rank_id == Rank.id)
        .where(Staff.post_id.in_(allowed_post_ids), Staff.status == "active")
        .group_by(Rank.id, Rank.code, Rank.name, Rank.hierarchy_order)
        .order_by(Rank.hierarchy_order.asc())
    ).all()
    strength_by_rank = [
        {"rank_code": rc, "rank_name": rn, "count": int(cnt)} for rc, rn, cnt in rank_counts
    ]

    return DashboardOut(
        summary_date=target_date,
        post_id=post_id,
        cards=DashboardSummaryCards(
            total_sanctioned_staff=int(total_sanctioned),
            total_active_employees=int(total_active),
            present_staff=present_staff,
            staff_on_leave=int(on_leave_cnt),
            staff_on_rest=int(on_rest_cnt),
            sick_staff=int(sick_cnt),
            staff_on_outstation=int(outstation_cnt),
            unassigned_duty_positions=unassigned_positions,
            deployment_completion_pct=completion_pct,
        ),
        shift_summaries=shift_summaries,
        upcoming_leave=upcoming_leave,
        pending_roster_approvals=pending_roster_approvals,
        recent_activity=recent_activity,
        strength_by_rank=strength_by_rank,
    )
