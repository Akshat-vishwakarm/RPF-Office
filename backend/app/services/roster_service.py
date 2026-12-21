"""Roster lifecycle, optimistic concurrency, assignment mutation, and revision service."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import (
    Assignment,
    DutyLocation,
    Post,
    Roster,
    RosterApproval,
    RosterRevision,
    Shift,
    Staff,
    User,
)
from app.schemas.roster import (
    AssignmentCreate,
    AssignmentOut,
    AssignmentUpdate,
    RosterApprovalOut,
    RosterDetailOut,
    RosterOut,
    RosterRevisionOut,
)
from app.services.audit_service import record_audit_log
from app.services.conflict_service import check_assignment_conflicts


def _bump_roster_version(db: Session, roster: Roster, expected_version: Optional[int]) -> None:
    """Enforce optimistic concurrency control to prevent lost updates during multi-user editing."""
    if expected_version is None:
        roster.version += 1
        db.flush()
        return

    stmt = (
        update(Roster)
        .where(Roster.id == roster.id, Roster.version == expected_version)
        .values(version=Roster.version + 1, updated_at=datetime.now(timezone.utc))
    )
    res = db.execute(stmt)
    if res.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Roster was modified by another user. Reload the latest version before saving.",
        )
    db.refresh(roster)


def _ensure_roster_editable(roster: Roster) -> None:
    if roster.status not in {"draft", "returned"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Roster in '{roster.status}' state cannot be edited directly. Create a revision if already published.",
        )


def serialize_assignment(db: Session, asn: Assignment) -> AssignmentOut:
    loc = db.get(DutyLocation, asn.duty_location_id)
    sh = db.get(Shift, asn.shift_id)
    st = db.get(Staff, asn.staff_id)
    return AssignmentOut(
        id=asn.id,
        roster_id=asn.roster_id,
        post_id=asn.post_id,
        roster_date=asn.roster_date,
        duty_location_id=asn.duty_location_id,
        duty_location_name=loc.name if loc else "Unknown",
        shift_id=asn.shift_id,
        shift_code=sh.code if sh else "",
        shift_name=sh.name if sh else "Unknown",
        shift_start=sh.start_time if sh else datetime.min.time(),
        shift_end=sh.end_time if sh else datetime.min.time(),
        crosses_midnight=sh.crosses_midnight if sh else False,
        staff_id=asn.staff_id,
        staff_code=st.employee_code if st else "",
        staff_name=st.full_name if st else "Unknown",
        rank_code=st.rank.code if st and st.rank else "",
        slot_index=asn.slot_index,
        notes=asn.notes,
        source_type=asn.source_type,
        created_at=asn.created_at,
        updated_at=asn.updated_at,
    )


def serialize_roster_summary(db: Session, roster: Roster) -> RosterOut:
    post = db.get(Post, roster.post_id)
    count = db.scalar(select(func.count(Assignment.id)).where(Assignment.roster_id == roster.id)) or 0
    return RosterOut(
        id=roster.id,
        post_id=roster.post_id,
        post_code=post.code if post else "",
        post_name=post.name if post else "",
        roster_date=roster.roster_date,
        status=roster.status,
        version=roster.version,
        current_revision_no=roster.current_revision_no,
        notes=roster.notes,
        created_by=roster.created_by,
        submitted_by=roster.submitted_by,
        submitted_at=roster.submitted_at,
        approved_by=roster.approved_by,
        approved_at=roster.approved_at,
        published_by=roster.published_by,
        published_at=roster.published_at,
        created_at=roster.created_at,
        updated_at=roster.updated_at,
        assignment_count=int(count),
    )


def serialize_roster_detail(db: Session, roster: Roster) -> RosterDetailOut:
    summary = serialize_roster_summary(db, roster)
    assignments = [serialize_assignment(db, a) for a in roster.assignments]

    user_ids = {ap.actor_id for ap in roster.approvals} | {rv.changed_by for rv in roster.revisions}
    users_by_id: Dict[uuid.UUID, User] = {}
    if user_ids:
        for u in db.scalars(select(User).where(User.id.in_(user_ids))).all():
            users_by_id[u.id] = u

    approvals = [
        RosterApprovalOut(
            id=ap.id,
            action=ap.action,
            from_status=ap.from_status,
            to_status=ap.to_status,
            actor_id=ap.actor_id,
            actor_name=users_by_id[ap.actor_id].full_name if ap.actor_id in users_by_id else "System",
            remarks=ap.remarks,
            created_at=ap.created_at,
        )
        for ap in roster.approvals
    ]
    revisions = [
        RosterRevisionOut(
            id=rv.id,
            revision_no=rv.revision_no,
            reason=rv.reason,
            changed_by=rv.changed_by,
            changed_by_name=users_by_id[rv.changed_by].full_name if rv.changed_by in users_by_id else "System",
            snapshot_json=rv.snapshot_json,
            created_at=rv.created_at,
        )
        for rv in roster.revisions
    ]
    return RosterDetailOut(
        **summary.model_dump(),
        assignments=assignments,
        approvals=approvals,
        revisions=revisions,
    )


def create_manual_assignment(
    db: Session,
    *,
    roster: Roster,
    payload: AssignmentCreate,
    actor_id: uuid.UUID,
    ip_address: Optional[str],
) -> AssignmentOut:
    """Validate conflicts and manually create a single roster assignment."""
    _ensure_roster_editable(roster)
    check = check_assignment_conflicts(
        db,
        roster=roster,
        duty_location_id=payload.duty_location_id,
        shift_id=payload.shift_id,
        staff_id=payload.staff_id,
    )
    if check.has_conflicts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": check.conflicts[0].message,
                "conflicts": [c.model_dump() for c in check.conflicts],
                "warnings": [w.model_dump() for w in check.warnings],
            },
        )
    if check.has_warnings and not payload.acknowledge_warnings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": check.warnings[0].message,
                "conflicts": [],
                "warnings": [w.model_dump() for w in check.warnings],
                "requires_acknowledgement": True,
            },
        )

    _bump_roster_version(db, roster, payload.expected_roster_version)

    asn = Assignment(
        roster_id=roster.id,
        post_id=roster.post_id,
        roster_date=roster.roster_date,
        duty_location_id=payload.duty_location_id,
        shift_id=payload.shift_id,
        staff_id=payload.staff_id,
        slot_index=payload.slot_index,
        notes=payload.notes,
        source_type="manual",
        created_by=actor_id,
        updated_by=actor_id,
    )
    db.add(asn)
    db.flush()

    record_audit_log(
        db,
        action="assignment.created",
        entity_type="assignment",
        entity_id=asn.id,
        user_id=actor_id,
        post_id=roster.post_id,
        metadata={
            "roster_id": str(roster.id),
            "roster_date": str(roster.roster_date),
            "staff_id": str(payload.staff_id),
            "shift_id": str(payload.shift_id),
            "duty_location_id": str(payload.duty_location_id),
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(asn)
    return serialize_assignment(db, asn)


def update_manual_assignment(
    db: Session,
    *,
    assignment: Assignment,
    roster: Roster,
    payload: AssignmentUpdate,
    actor_id: uuid.UUID,
    ip_address: Optional[str],
) -> AssignmentOut:
    """Validate conflicts and update an existing manual assignment."""
    _ensure_roster_editable(roster)
    target_loc_id = payload.duty_location_id or assignment.duty_location_id
    target_shift_id = payload.shift_id or assignment.shift_id
    target_staff_id = payload.staff_id or assignment.staff_id

    check = check_assignment_conflicts(
        db,
        roster=roster,
        duty_location_id=target_loc_id,
        shift_id=target_shift_id,
        staff_id=target_staff_id,
        exclude_assignment_id=assignment.id,
    )
    if check.has_conflicts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": check.conflicts[0].message,
                "conflicts": [c.model_dump() for c in check.conflicts],
                "warnings": [w.model_dump() for w in check.warnings],
            },
        )
    if check.has_warnings and not payload.acknowledge_warnings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": check.warnings[0].message,
                "conflicts": [],
                "warnings": [w.model_dump() for w in check.warnings],
                "requires_acknowledgement": True,
            },
        )

    _bump_roster_version(db, roster, payload.expected_roster_version)

    previous = {
        "staff_id": str(assignment.staff_id),
        "shift_id": str(assignment.shift_id),
        "duty_location_id": str(assignment.duty_location_id),
    }
    assignment.duty_location_id = target_loc_id
    assignment.shift_id = target_shift_id
    assignment.staff_id = target_staff_id
    if payload.slot_index is not None:
        assignment.slot_index = payload.slot_index
    if payload.notes is not None:
        assignment.notes = payload.notes
    assignment.updated_by = actor_id

    record_audit_log(
        db,
        action="assignment.updated",
        entity_type="assignment",
        entity_id=assignment.id,
        user_id=actor_id,
        post_id=roster.post_id,
        metadata={
            "roster_id": str(roster.id),
            "previous": previous,
            "current": {
                "staff_id": str(target_staff_id),
                "shift_id": str(target_shift_id),
                "duty_location_id": str(target_loc_id),
            },
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(assignment)
    return serialize_assignment(db, assignment)


def remove_manual_assignment(
    db: Session,
    *,
    assignment: Assignment,
    roster: Roster,
    expected_version: Optional[int],
    actor_id: uuid.UUID,
    ip_address: Optional[str],
) -> None:
    _ensure_roster_editable(roster)
    _bump_roster_version(db, roster, expected_version)
    snapshot = {
        "roster_id": str(roster.id),
        "staff_id": str(assignment.staff_id),
        "shift_id": str(assignment.shift_id),
        "duty_location_id": str(assignment.duty_location_id),
    }
    asn_id = assignment.id
    db.delete(assignment)
    record_audit_log(
        db,
        action="assignment.removed",
        entity_type="assignment",
        entity_id=asn_id,
        user_id=actor_id,
        post_id=roster.post_id,
        metadata=snapshot,
        ip_address=ip_address,
    )
    db.commit()


def transition_roster_status(
    db: Session,
    *,
    roster: Roster,
    action: str,
    expected_version: int,
    actor_id: uuid.UUID,
    remarks: Optional[str],
    ip_address: Optional[str],
) -> RosterDetailOut:
    """Apply validated roster approval lifecycle transition."""
    allowed: Dict[str, tuple[set[str], str]] = {
        "submit": ({"draft", "returned"}, "submitted"),
        "return": ({"submitted"}, "returned"),
        "approve": ({"submitted"}, "approved"),
        "publish": ({"approved"}, "published"),
        "archive": ({"published"}, "archived"),
    }
    if action not in allowed:
        raise HTTPException(status_code=400, detail=f"Unsupported workflow action: {action}")
    valid_sources, target_status = allowed[action]
    if roster.status not in valid_sources:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot perform '{action}' on roster in '{roster.status}' state.",
        )

    _bump_roster_version(db, roster, expected_version)

    prev_status = roster.status
    roster.status = target_status
    now = datetime.now(timezone.utc)
    if action == "submit":
        roster.submitted_by = actor_id
        roster.submitted_at = now
    elif action == "approve":
        roster.approved_by = actor_id
        roster.approved_at = now
    elif action == "publish":
        roster.published_by = actor_id
        roster.published_at = now

    action_label = {
        "submit": "submitted",
        "return": "returned",
        "approve": "approved",
        "publish": "published",
        "archive": "archived",
    }[action]

    db.add(
        RosterApproval(
            roster_id=roster.id,
            action=action_label,
            from_status=prev_status,
            to_status=target_status,
            actor_id=actor_id,
            remarks=remarks,
        )
    )
    record_audit_log(
        db,
        action=f"roster.{action_label}",
        entity_type="roster",
        entity_id=roster.id,
        user_id=actor_id,
        post_id=roster.post_id,
        metadata={
            "roster_date": str(roster.roster_date),
            "from_status": prev_status,
            "to_status": target_status,
            "remarks": remarks,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(roster)
    return serialize_roster_detail(db, roster)


def revise_published_roster(
    db: Session,
    *,
    roster: Roster,
    expected_version: int,
    reason: str,
    actor_id: uuid.UUID,
    ip_address: Optional[str],
) -> RosterDetailOut:
    """Create an immutable revision snapshot before reopening a published roster for controlled editing."""
    if roster.status != "published":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only published rosters require a formal revision workflow.",
        )

    _bump_roster_version(db, roster, expected_version)

    snapshot_assignments: List[Dict[str, Any]] = []
    for a in roster.assignments:
        serialized = serialize_assignment(db, a)
        snapshot_assignments.append(
            {
                "id": str(serialized.id),
                "duty_location_id": str(serialized.duty_location_id),
                "duty_location_name": serialized.duty_location_name,
                "shift_id": str(serialized.shift_id),
                "shift_name": serialized.shift_name,
                "staff_id": str(serialized.staff_id),
                "staff_code": serialized.staff_code,
                "staff_name": serialized.staff_name,
                "rank_code": serialized.rank_code,
                "notes": serialized.notes,
            }
        )

    next_rev = roster.current_revision_no + 1
    db.add(
        RosterRevision(
            roster_id=roster.id,
            revision_no=next_rev,
            reason=reason,
            changed_by=actor_id,
            snapshot_json={
                "roster_date": str(roster.roster_date),
                "previous_status": roster.status,
                "notes": roster.notes,
                "assignments": snapshot_assignments,
            },
        )
    )
    roster.current_revision_no = next_rev
    roster.status = "draft"

    db.add(
        RosterApproval(
            roster_id=roster.id,
            action="revised",
            from_status="published",
            to_status="draft",
            actor_id=actor_id,
            remarks=reason,
        )
    )
    record_audit_log(
        db,
        action="roster.revised",
        entity_type="roster",
        entity_id=roster.id,
        user_id=actor_id,
        post_id=roster.post_id,
        metadata={
            "revision_no": next_rev,
            "reason": reason,
            "roster_date": str(roster.roster_date),
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(roster)
    return serialize_roster_detail(db, roster)
