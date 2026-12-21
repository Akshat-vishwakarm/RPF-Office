"""Daily duty deployment roster CRUD, staff availability, and approval workflow endpoints."""

import uuid
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.middleware.rate_limit import client_ip_from_request
from app.models.organization import Post
from app.models.roster import Roster
from app.schemas.common import PaginatedResponse
from app.schemas.roster import (
    RosterCreate,
    RosterDetailOut,
    RosterOut,
    RosterReviseRequest,
    RosterUpdate,
    RosterWorkflowRequest,
    StaffAvailabilityItem,
)
from app.services.audit_service import record_audit_log
from app.services.conflict_service import compute_staff_availability
from app.services.roster_service import (
    _bump_roster_version,
    _ensure_roster_editable,
    revise_published_roster,
    serialize_roster_detail,
    serialize_roster_summary,
    transition_roster_status,
)

router = APIRouter(prefix="/rosters", tags=["Rosters"])


def _is_viewer_only(ctx: CurrentUserContext) -> bool:
    return not (ctx.has_permission("rosters:edit") or ctx.has_permission("rosters:approve"))


@router.get("", response_model=PaginatedResponse[RosterOut])
def list_rosters(
    post_id: Optional[uuid.UUID] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: CurrentUserContext = Depends(require_permissions("rosters:view")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[RosterOut]:
    stmt = select(Roster)
    if post_id:
        ensure_post_access(ctx, post_id)
        stmt = stmt.where(Roster.post_id == post_id)
    elif not (ctx.user.can_access_all_posts or "admin" in ctx.role_codes):
        if not ctx.post_ids:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        stmt = stmt.where(Roster.post_id.in_(ctx.post_ids))

    if _is_viewer_only(ctx):
        stmt = stmt.where(Roster.status.in_(["published", "archived"]))

    if status_filter:
        stmt = stmt.where(Roster.status == status_filter)
    if from_date:
        stmt = stmt.where(Roster.roster_date >= from_date)
    if to_date:
        stmt = stmt.where(Roster.roster_date <= to_date)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Roster.roster_date.desc(), Roster.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedResponse(
        items=[serialize_roster_summary(db, r) for r in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=RosterDetailOut, status_code=status.HTTP_201_CREATED)
def create_roster(
    payload: RosterCreate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:create")),
    db: Session = Depends(get_db),
) -> RosterDetailOut:
    ensure_post_access(ctx, payload.post_id)
    post = db.get(Post, payload.post_id)
    if not post or not post.is_active:
        raise HTTPException(status_code=400, detail="RPF post is invalid or inactive")

    existing = db.scalar(
        select(Roster).where(
            Roster.post_id == payload.post_id,
            Roster.roster_date == payload.roster_date,
        )
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"A roster already exists for {post.code} on {payload.roster_date}",
        )

    roster = Roster(
        post_id=payload.post_id,
        roster_date=payload.roster_date,
        status="draft",
        version=1,
        notes=payload.notes,
        created_by=ctx.id,
    )
    db.add(roster)
    db.flush()

    record_audit_log(
        db,
        action="roster.created",
        entity_type="roster",
        entity_id=roster.id,
        user_id=ctx.id,
        post_id=roster.post_id,
        metadata={"roster_date": str(roster.roster_date)},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(roster)
    return serialize_roster_detail(db, roster)


@router.get("/{roster_id}", response_model=RosterDetailOut)
def get_roster(
    roster_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:view")),
    db: Session = Depends(get_db),
) -> RosterDetailOut:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    if _is_viewer_only(ctx) and roster.status not in {"published", "archived"}:
        raise HTTPException(status_code=403, detail="Viewers may only view published rosters")
    return serialize_roster_detail(db, roster)


@router.put("/{roster_id}", response_model=RosterDetailOut)
def update_roster_notes(
    roster_id: uuid.UUID,
    payload: RosterUpdate,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:edit")),
    db: Session = Depends(get_db),
) -> RosterDetailOut:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    _ensure_roster_editable(roster)
    _bump_roster_version(db, roster, payload.expected_version)
    roster.notes = payload.notes
    record_audit_log(
        db,
        action="roster.updated",
        entity_type="roster",
        entity_id=roster.id,
        user_id=ctx.id,
        post_id=roster.post_id,
        metadata={"roster_date": str(roster.roster_date)},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(roster)
    return serialize_roster_detail(db, roster)


@router.get("/{roster_id}/availability", response_model=List[StaffAvailabilityItem])
def get_roster_staff_availability(
    roster_id: uuid.UUID,
    shift_id: Optional[uuid.UUID] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permissions("rosters:view")),
    db: Session = Depends(get_db),
) -> List[StaffAvailabilityItem]:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    return compute_staff_availability(
        db,
        post_id=roster.post_id,
        roster_date=roster.roster_date,
        shift_id=shift_id,
    )


@router.post("/{roster_id}/submit", response_model=RosterDetailOut)
def submit_roster(
    roster_id: uuid.UUID,
    payload: RosterWorkflowRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:submit")),
    db: Session = Depends(get_db),
) -> RosterDetailOut:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    return transition_roster_status(
        db,
        roster=roster,
        action="submit",
        expected_version=payload.expected_version,
        actor_id=ctx.id,
        remarks=payload.remarks,
        ip_address=client_ip_from_request(request),
    )


@router.post("/{roster_id}/return", response_model=RosterDetailOut)
def return_roster(
    roster_id: uuid.UUID,
    payload: RosterWorkflowRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:approve")),
    db: Session = Depends(get_db),
) -> RosterDetailOut:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    return transition_roster_status(
        db,
        roster=roster,
        action="return",
        expected_version=payload.expected_version,
        actor_id=ctx.id,
        remarks=payload.remarks,
        ip_address=client_ip_from_request(request),
    )


@router.post("/{roster_id}/approve", response_model=RosterDetailOut)
def approve_roster(
    roster_id: uuid.UUID,
    payload: RosterWorkflowRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:approve")),
    db: Session = Depends(get_db),
) -> RosterDetailOut:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    return transition_roster_status(
        db,
        roster=roster,
        action="approve",
        expected_version=payload.expected_version,
        actor_id=ctx.id,
        remarks=payload.remarks,
        ip_address=client_ip_from_request(request),
    )


@router.post("/{roster_id}/publish", response_model=RosterDetailOut)
def publish_roster(
    roster_id: uuid.UUID,
    payload: RosterWorkflowRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:publish")),
    db: Session = Depends(get_db),
) -> RosterDetailOut:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    return transition_roster_status(
        db,
        roster=roster,
        action="publish",
        expected_version=payload.expected_version,
        actor_id=ctx.id,
        remarks=payload.remarks,
        ip_address=client_ip_from_request(request),
    )


@router.post("/{roster_id}/archive", response_model=RosterDetailOut)
def archive_roster(
    roster_id: uuid.UUID,
    payload: RosterWorkflowRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:publish")),
    db: Session = Depends(get_db),
) -> RosterDetailOut:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    return transition_roster_status(
        db,
        roster=roster,
        action="archive",
        expected_version=payload.expected_version,
        actor_id=ctx.id,
        remarks=payload.remarks,
        ip_address=client_ip_from_request(request),
    )


@router.post("/{roster_id}/revise", response_model=RosterDetailOut)
def revise_roster(
    roster_id: uuid.UUID,
    payload: RosterReviseRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("rosters:revise")),
    db: Session = Depends(get_db),
) -> RosterDetailOut:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)
    return revise_published_roster(
        db,
        roster=roster,
        expected_version=payload.expected_version,
        reason=payload.reason.strip(),
        actor_id=ctx.id,
        ip_address=client_ip_from_request(request),
    )
