"""Manual duty assignment CRUD and backend conflict-check endpoints."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.roster import Assignment, Roster
from app.schemas.common import MessageResponse
from app.schemas.roster import (
    AssignmentCheckOut,
    AssignmentCheckRequest,
    AssignmentCreate,
    AssignmentOut,
    AssignmentUpdate,
)
from app.services.conflict_service import check_assignment_conflicts
from app.services.roster_service import (
    create_manual_assignment,
    remove_manual_assignment,
    update_manual_assignment,
)

router = APIRouter(prefix="/assignments", tags=["Duty Assignments"])


@router.post("/check", response_model=AssignmentCheckOut)
def check_assignment(
    payload: AssignmentCheckRequest,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:view")),
    db: Session = Depends(get_db),
) -> AssignmentCheckOut:
    """Validate a candidate manual assignment for all conflicts without mutating state."""
    roster = db.get(Roster, payload.roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    return check_assignment_conflicts(
        db,
        roster=roster,
        duty_location_id=payload.duty_location_id,
        shift_id=payload.shift_id,
        staff_id=payload.staff_id,
        exclude_assignment_id=payload.exclude_assignment_id,
    )


@router.post("", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED)
def create_assignment(
    payload: AssignmentCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:edit")),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    """Manually assign a staff member to a roster duty location and shift."""
    roster = db.get(Roster, payload.roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    return create_manual_assignment(
        db,
        roster=roster,
        payload=payload,
        actor_id=ctx.id,
        ip_address=client_ip_from_request(request),
    )


@router.put("/{assignment_id}", response_model=AssignmentOut)
def update_assignment(
    assignment_id: uuid.UUID,
    payload: AssignmentUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:edit")),
    db: Session = Depends(get_db),
) -> AssignmentOut:
    assignment = db.get(Assignment, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    roster = db.get(Roster, assignment.roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Parent roster not found")
    ensure_post_access(ctx, roster.post_id)
    return update_manual_assignment(
        db,
        assignment=assignment,
        roster=roster,
        payload=payload,
        actor_id=ctx.id,
        ip_address=client_ip_from_request(request),
    )


@router.delete("/{assignment_id}", response_model=MessageResponse)
def delete_assignment(
    assignment_id: uuid.UUID,
    request: Request,
    expected_roster_version: Optional[int] = Query(default=None, ge=1),
    ctx: CurrentUserContext = Depends(require_permissions("rosters:edit")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    assignment = db.get(Assignment, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    roster = db.get(Roster, assignment.roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Parent roster not found")
    ensure_post_access(ctx, roster.post_id)
    remove_manual_assignment(
        db,
        assignment=assignment,
        roster=roster,
        expected_version=expected_roster_version,
        actor_id=ctx.id,
        ip_address=client_ip_from_request(request),
    )
    return MessageResponse(message="Assignment removed")
