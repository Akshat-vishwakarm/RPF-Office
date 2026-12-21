"""Schemas for Rosters, Manual Assignments, Conflict Detection, and Workflow Transitions."""

import uuid
from datetime import date, datetime, time
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ConflictIssue(BaseModel):
    """Structured conflict or scheduling warning detected on backend validation."""

    code: str
    severity: str  # 'error' (hard conflict) or 'warning' (configurable rule e.g. rest-period)
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


class AssignmentCreate(BaseModel):
    roster_id: uuid.UUID
    duty_location_id: uuid.UUID
    shift_id: uuid.UUID
    staff_id: uuid.UUID
    slot_index: int = Field(default=1, ge=1, le=20)
    notes: Optional[str] = None
    expected_roster_version: Optional[int] = Field(default=None, ge=1)
    acknowledge_warnings: bool = False


class AssignmentUpdate(BaseModel):
    duty_location_id: Optional[uuid.UUID] = None
    shift_id: Optional[uuid.UUID] = None
    staff_id: Optional[uuid.UUID] = None
    slot_index: Optional[int] = Field(default=None, ge=1, le=20)
    notes: Optional[str] = None
    expected_roster_version: Optional[int] = Field(default=None, ge=1)
    acknowledge_warnings: bool = False


class AssignmentCheckRequest(BaseModel):
    roster_id: uuid.UUID
    duty_location_id: uuid.UUID
    shift_id: uuid.UUID
    staff_id: uuid.UUID
    exclude_assignment_id: Optional[uuid.UUID] = None


class AssignmentCheckOut(BaseModel):
    has_conflicts: bool
    has_warnings: bool
    conflicts: List[ConflictIssue]
    warnings: List[ConflictIssue]


class AssignmentOut(BaseModel):
    id: uuid.UUID
    roster_id: uuid.UUID
    post_id: uuid.UUID
    roster_date: date
    duty_location_id: uuid.UUID
    duty_location_name: str
    shift_id: uuid.UUID
    shift_code: str
    shift_name: str
    shift_start: time
    shift_end: time
    crosses_midnight: bool
    staff_id: uuid.UUID
    staff_code: str
    staff_name: str
    rank_code: str
    slot_index: int
    notes: Optional[str] = None
    source_type: str
    created_at: datetime
    updated_at: datetime


class RosterApprovalOut(BaseModel):
    id: uuid.UUID
    action: str
    from_status: str
    to_status: str
    actor_id: uuid.UUID
    actor_name: str
    remarks: Optional[str] = None
    created_at: datetime


class RosterRevisionOut(BaseModel):
    id: uuid.UUID
    revision_no: int
    reason: str
    changed_by: uuid.UUID
    changed_by_name: str
    snapshot_json: Dict[str, Any]
    created_at: datetime


class RosterCreate(BaseModel):
    post_id: uuid.UUID
    roster_date: date
    notes: Optional[str] = None


class RosterUpdate(BaseModel):
    notes: Optional[str] = None
    expected_version: int = Field(ge=1)


class RosterWorkflowRequest(BaseModel):
    expected_version: int = Field(ge=1)
    remarks: Optional[str] = None


class RosterReviseRequest(BaseModel):
    expected_version: int = Field(ge=1)
    reason: str = Field(min_length=5, max_length=500)


class RosterOut(BaseModel):
    id: uuid.UUID
    post_id: uuid.UUID
    post_code: str
    post_name: str
    roster_date: date
    status: str
    version: int
    current_revision_no: int
    notes: Optional[str] = None
    created_by: uuid.UUID
    submitted_by: Optional[uuid.UUID] = None
    submitted_at: Optional[datetime] = None
    approved_by: Optional[uuid.UUID] = None
    approved_at: Optional[datetime] = None
    published_by: Optional[uuid.UUID] = None
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    assignment_count: int = 0


class RosterDetailOut(RosterOut):
    assignments: List[AssignmentOut] = Field(default_factory=list)
    approvals: List[RosterApprovalOut] = Field(default_factory=list)
    revisions: List[RosterRevisionOut] = Field(default_factory=list)


class StaffAvailabilityItem(BaseModel):
    id: uuid.UUID
    employee_code: str
    full_name: str
    rank_code: str
    status: str
    availability_status: str  # 'available' | 'assigned' | 'leave' | 'rest' | 'sick' | 'overstay' | 'outstation' | 'inactive'
    availability_detail: Optional[str] = None
