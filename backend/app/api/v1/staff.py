"""Employee name search and floating 7-day duty history endpoints."""

from datetime import date
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import assert_post_access, get_accessible_posts, require_permission
from app.core.database import get_db
from app.models.auth import User
from app.models.register import StaffMember
from app.schemas.staff import StaffDutyHistoryOut, StaffSuggestionOut
from app.services.staff_history_service import (
    get_duty_history_by_name,
    get_duty_history_for_staff,
    search_staff_members,
)

router = APIRouter(prefix="/staff", tags=["Staff & Duty History"])


@router.get("/search", response_model=List[StaffSuggestionOut])
def search_staff(
    q: str = Query(..., min_length=1, max_length=120),
    post_id: Optional[uuid.UUID] = Query(default=None),
    limit: int = Query(default=12, ge=1, le=30),
    user: User = Depends(require_permission("sheets.view")),
    db: Session = Depends(get_db),
) -> List[StaffSuggestionOut]:
    if post_id is not None:
        assert_post_access(db, user, post_id)
        post_ids = [post_id]
    else:
        post_ids = [p.id for p in get_accessible_posts(db, user)]
    return search_staff_members(db, query=q, post_ids=post_ids, limit=limit)


@router.get("/duty-history/by-name", response_model=StaffDutyHistoryOut)
def get_history_by_name(
    name: str = Query(..., min_length=2, max_length=150),
    reference_date: date = Query(...),
    days: int = Query(default=7, ge=1, le=31),
    post_id: Optional[uuid.UUID] = Query(default=None),
    user: User = Depends(require_permission("sheets.view")),
    db: Session = Depends(get_db),
) -> StaffDutyHistoryOut:
    if post_id is not None:
        assert_post_access(db, user, post_id)
        post_ids = [post_id]
    else:
        post_ids = [p.id for p in get_accessible_posts(db, user)]
    return get_duty_history_by_name(
        db,
        raw_name=name,
        post_ids=post_ids,
        reference_date=reference_date,
        days=days,
    )


@router.get("/{employee_id}/duty-history", response_model=StaffDutyHistoryOut)
def get_employee_duty_history(
    employee_id: uuid.UUID,
    reference_date: date = Query(...),
    days: int = Query(default=7, ge=1, le=31),
    user: User = Depends(require_permission("sheets.view")),
    db: Session = Depends(get_db),
) -> StaffDutyHistoryOut:
    staff = db.get(StaffMember, employee_id)
    if not staff:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found",
        )
    assert_post_access(db, user, staff.post_id)
    return get_duty_history_for_staff(
        db,
        staff=staff,
        reference_date=reference_date,
        days=days,
    )
