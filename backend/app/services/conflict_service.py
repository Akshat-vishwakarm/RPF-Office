"""Backend-enforced duty assignment conflict detection and availability service.

IMPORTANT: Duty allocation is strictly manual. This module only detects conflicts,
evaluates scheduling warnings, and reports staff availability. It NEVER auto-assigns.
"""

import uuid
from datetime import date, datetime, time, timedelta
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Assignment,
    DutyLocation,
    ExternalDeployment,
    LeaveRecord,
    Post,
    Roster,
    Shift,
    Staff,
    SystemSetting,
)
from app.schemas.roster import AssignmentCheckOut, ConflictIssue, StaffAvailabilityItem


def shift_interval(roster_date: date, shift: Shift) -> Tuple[datetime, datetime]:
    """Compute exact [start_dt, end_dt) interval handling midnight crossover."""
    start_dt = datetime.combine(roster_date, shift.start_time)
    end_date = roster_date + timedelta(days=1) if shift.crosses_midnight or shift.end_time <= shift.start_time else roster_date
    end_dt = datetime.combine(end_date, shift.end_time)
    return start_dt, end_dt


def intervals_overlap(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """Return True if half-open intervals [a_start, a_end) and [b_start, b_end) intersect."""
    return a_start < b_end and b_start < a_end


def _get_rest_rule(db: Session, shift: Shift) -> Tuple[int, bool]:
    setting = db.scalar(select(SystemSetting).where(SystemSetting.key == "min_rest_hours_between_shifts"))
    if setting and isinstance(setting.value_json, dict):
        hours = int(setting.value_json.get("hours", shift.min_rest_hours))
        hard_block = bool(setting.value_json.get("enforce_hard_block", True))
        return max(hours, shift.min_rest_hours), hard_block
    return shift.min_rest_hours, True


def check_assignment_conflicts(
    db: Session,
    *,
    roster: Roster,
    duty_location_id: uuid.UUID,
    shift_id: uuid.UUID,
    staff_id: uuid.UUID,
    exclude_assignment_id: Optional[uuid.UUID] = None,
) -> AssignmentCheckOut:
    """Run all 9 backend conflict and scheduling-rule checks for a candidate manual assignment."""
    conflicts: List[ConflictIssue] = []
    warnings: List[ConflictIssue] = []

    staff = db.get(Staff, staff_id)
    if not staff:
        conflicts.append(
            ConflictIssue(
                code="STAFF_NOT_FOUND",
                severity="error",
                message="Selected staff member does not exist.",
            )
        )
        return AssignmentCheckOut(has_conflicts=True, has_warnings=False, conflicts=conflicts, warnings=warnings)

    # 5. Inactive employee check
    if staff.status != "active":
        conflicts.append(
            ConflictIssue(
                code="STAFF_INACTIVE",
                severity="error",
                message=f"{staff.full_name} ({staff.employee_code}) is {staff.status} and cannot be assigned duty.",
                details={"status": staff.status},
            )
        )

    # 7. Duty location validity check
    location = db.get(DutyLocation, duty_location_id)
    if not location or location.post_id != roster.post_id:
        conflicts.append(
            ConflictIssue(
                code="INVALID_LOCATION",
                severity="error",
                message="Selected duty location is invalid for this RPF post.",
            )
        )
    elif not location.is_active:
        conflicts.append(
            ConflictIssue(
                code="INACTIVE_LOCATION",
                severity="error",
                message=f"Duty location '{location.name}' is inactive.",
            )
        )

    # 6. Shift validity check
    shift = db.get(Shift, shift_id)
    if not shift or shift.post_id != roster.post_id:
        conflicts.append(
            ConflictIssue(
                code="INVALID_SHIFT",
                severity="error",
                message="Selected shift is invalid for this RPF post.",
            )
        )
        return AssignmentCheckOut(
            has_conflicts=bool(conflicts),
            has_warnings=bool(warnings),
            conflicts=conflicts,
            warnings=warnings,
        )
    if not shift.is_active:
        conflicts.append(
            ConflictIssue(
                code="INACTIVE_SHIFT",
                severity="error",
                message=f"Shift '{shift.name}' is inactive.",
            )
        )

    # 8. Duplicate assignment check
    dup_stmt = select(Assignment).where(
        Assignment.roster_id == roster.id,
        Assignment.duty_location_id == duty_location_id,
        Assignment.shift_id == shift_id,
        Assignment.staff_id == staff_id,
    )
    if exclude_assignment_id:
        dup_stmt = dup_stmt.where(Assignment.id != exclude_assignment_id)
    if db.scalar(dup_stmt):
        conflicts.append(
            ConflictIssue(
                code="DUPLICATE_ASSIGNMENT",
                severity="error",
                message=f"{staff.full_name} is already assigned to this location and shift.",
            )
        )

    # 2 & 3. Approved leave / Rest / Sick / Overstay check
    leave_rows = db.scalars(
        select(LeaveRecord).where(
            LeaveRecord.staff_id == staff_id,
            LeaveRecord.status == "approved",
            LeaveRecord.start_date <= roster.roster_date,
            LeaveRecord.end_date >= roster.roster_date,
        )
    ).all()
    for lv in leave_rows:
        if lv.category in {"SICK", "OVERSTAY"}:
            conflicts.append(
                ConflictIssue(
                    code="STAFF_SICK_OR_OVERSTAY",
                    severity="error",
                    message=f"{staff.full_name} is marked {lv.category} from {lv.start_date} to {lv.end_date}.",
                    details={"category": lv.category, "start_date": str(lv.start_date), "end_date": str(lv.end_date)},
                )
            )
        else:
            conflicts.append(
                ConflictIssue(
                    code="STAFF_ON_APPROVED_LEAVE",
                    severity="error",
                    message=f"{staff.full_name} has approved {lv.category} from {lv.start_date} to {lv.end_date}.",
                    details={"category": lv.category, "start_date": str(lv.start_date), "end_date": str(lv.end_date)},
                )
            )

    # 9a. Outstation / External deployment check
    ext_rows = db.scalars(
        select(ExternalDeployment).where(
            ExternalDeployment.staff_id == staff_id,
            ExternalDeployment.status.in_(["scheduled", "active"]),
            ExternalDeployment.start_date <= roster.roster_date,
            ExternalDeployment.end_date >= roster.roster_date,
        )
    ).all()
    for ext in ext_rows:
        conflicts.append(
            ConflictIssue(
                code="STAFF_ON_OUTSTATION_DUTY",
                severity="error",
                message=f"{staff.full_name} is on outstation duty ({ext.assignment_type} at {ext.destination}) from {ext.start_date} to {ext.end_date}.",
                details={"destination": ext.destination, "assignment_type": ext.assignment_type},
            )
        )

    # 1, 4 & 9b. Overlapping shift (including midnight-crossing & cross-post) and rest-period checks
    cand_start, cand_end = shift_interval(roster.roster_date, shift)
    window_start = roster.roster_date - timedelta(days=1)
    window_end = roster.roster_date + timedelta(days=1)

    nearby_stmt = (
        select(Assignment, Shift, Post, DutyLocation)
        .join(Shift, Assignment.shift_id == Shift.id)
        .join(Post, Assignment.post_id == Post.id)
        .join(DutyLocation, Assignment.duty_location_id == DutyLocation.id)
        .join(Roster, Assignment.roster_id == Roster.id)
        .where(
            Assignment.staff_id == staff_id,
            Assignment.roster_date >= window_start,
            Assignment.roster_date <= window_end,
            Roster.status != "archived",
        )
    )
    if exclude_assignment_id:
        nearby_stmt = nearby_stmt.where(Assignment.id != exclude_assignment_id)

    min_rest_hours, enforce_hard_block = _get_rest_rule(db, shift)

    for existing_asn, ex_shift, ex_post, ex_loc in db.execute(nearby_stmt).all():
        ex_start, ex_end = shift_interval(existing_asn.roster_date, ex_shift)
        if intervals_overlap(cand_start, cand_end, ex_start, ex_end):
            if existing_asn.post_id != roster.post_id:
                conflicts.append(
                    ConflictIssue(
                        code="CROSS_POST_ASSIGNMENT",
                        severity="error",
                        message=f"{staff.full_name} is already assigned to another post ({ex_post.code} - {ex_loc.name}) during overlapping shift {ex_shift.name} on {existing_asn.roster_date}.",
                        details={"post_code": ex_post.code, "roster_date": str(existing_asn.roster_date)},
                    )
                )
            else:
                conflicts.append(
                    ConflictIssue(
                        code="OVERLAPPING_SHIFT",
                        severity="error",
                        message=f"Employee already has an overlapping assignment ({ex_loc.name}, {ex_shift.name} on {existing_asn.roster_date}).",
                        details={"location": ex_loc.name, "shift": ex_shift.name, "roster_date": str(existing_asn.roster_date)},
                    )
                )
        elif min_rest_hours > 0:
            if ex_end <= cand_start:
                gap_hours = (cand_start - ex_end).total_seconds() / 3600.0
            else:
                gap_hours = (ex_start - cand_end).total_seconds() / 3600.0
            if gap_hours < min_rest_hours:
                issue = ConflictIssue(
                    code="INSUFFICIENT_REST_PERIOD",
                    severity="error" if enforce_hard_block else "warning",
                    message=(
                        f"{staff.full_name} has only {gap_hours:.1f}h rest between {ex_shift.name} ({existing_asn.roster_date}) "
                        f"and {shift.name} ({roster.roster_date}); minimum required is {min_rest_hours}h."
                    ),
                    details={"gap_hours": round(gap_hours, 2), "min_rest_hours": min_rest_hours},
                )
                if enforce_hard_block:
                    conflicts.append(issue)
                else:
                    warnings.append(issue)

    return AssignmentCheckOut(
        has_conflicts=bool(conflicts),
        has_warnings=bool(warnings),
        conflicts=conflicts,
        warnings=warnings,
    )


def compute_staff_availability(
    db: Session,
    *,
    post_id: uuid.UUID,
    roster_date: date,
    shift_id: Optional[uuid.UUID] = None,
) -> List[StaffAvailabilityItem]:
    """Return staff list for a post annotated with real-time availability status for manual selection."""
    staff_rows = db.scalars(
        select(Staff).where(Staff.post_id == post_id).order_by(Staff.full_name.asc())
    ).all()

    leave_by_staff: Dict[uuid.UUID, LeaveRecord] = {}
    for lv in db.scalars(
        select(LeaveRecord).where(
            LeaveRecord.staff_id.in_([s.id for s in staff_rows]) if staff_rows else False,
            LeaveRecord.status == "approved",
            LeaveRecord.start_date <= roster_date,
            LeaveRecord.end_date >= roster_date,
        )
    ).all():
        leave_by_staff[lv.staff_id] = lv

    ext_by_staff: Dict[uuid.UUID, ExternalDeployment] = {}
    for ext in db.scalars(
        select(ExternalDeployment).where(
            ExternalDeployment.staff_id.in_([s.id for s in staff_rows]) if staff_rows else False,
            ExternalDeployment.status.in_(["scheduled", "active"]),
            ExternalDeployment.start_date <= roster_date,
            ExternalDeployment.end_date >= roster_date,
        )
    ).all():
        ext_by_staff[ext.staff_id] = ext

    assigned_by_staff: Dict[uuid.UUID, List[str]] = {}
    target_shift = db.get(Shift, shift_id) if shift_id else None
    target_interval = shift_interval(roster_date, target_shift) if target_shift else None

    window_start = roster_date - timedelta(days=1)
    window_end = roster_date + timedelta(days=1)
    if staff_rows:
        asn_rows = db.execute(
            select(Assignment, Shift, DutyLocation)
            .join(Shift, Assignment.shift_id == Shift.id)
            .join(DutyLocation, Assignment.duty_location_id == DutyLocation.id)
            .where(
                Assignment.staff_id.in_([s.id for s in staff_rows]),
                Assignment.roster_date >= window_start,
                Assignment.roster_date <= window_end,
            )
        ).all()
        for asn, sh, loc in asn_rows:
            if target_interval:
                if intervals_overlap(*target_interval, *shift_interval(asn.roster_date, sh)):
                    assigned_by_staff.setdefault(asn.staff_id, []).append(f"{sh.name} @ {loc.name}")
            elif asn.roster_date == roster_date:
                assigned_by_staff.setdefault(asn.staff_id, []).append(f"{sh.name} @ {loc.name}")

    result: List[StaffAvailabilityItem] = []
    for st in staff_rows:
        avail = "available"
        detail: Optional[str] = None
        if st.status != "active":
            avail = "inactive"
            detail = st.status.title()
        elif st.id in leave_by_staff:
            lv = leave_by_staff[st.id]
            if lv.category == "SICK":
                avail = "sick"
            elif lv.category == "OVERSTAY":
                avail = "overstay"
            elif lv.category in {"R", "CR"}:
                avail = "rest"
            else:
                avail = "leave"
            detail = f"{lv.category} ({lv.start_date} to {lv.end_date})"
        elif st.id in ext_by_staff:
            ext = ext_by_staff[st.id]
            avail = "outstation"
            detail = f"{ext.assignment_type} - {ext.destination}"
        elif st.id in assigned_by_staff:
            avail = "assigned"
            detail = "; ".join(assigned_by_staff[st.id])

        result.append(
            StaffAvailabilityItem(
                id=st.id,
                employee_code=st.employee_code,
                full_name=st.full_name,
                rank_code=st.rank.code,
                status=st.status,
                availability_status=avail,
                availability_detail=detail,
            )
        )
    return result
