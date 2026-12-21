"""Schemas for Dashboard, OCR Import, Audit Logs, Reports, and System Settings."""

import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ShiftSummaryItem(BaseModel):
    shift_id: uuid.UUID
    shift_code: str
    shift_name: str
    start_time: str
    end_time: str
    assigned_count: int
    required_positions: int


class DashboardSummaryCards(BaseModel):
    total_sanctioned_staff: int
    total_active_employees: int
    present_staff: int
    staff_on_leave: int
    staff_on_rest: int
    sick_staff: int
    staff_on_outstation: int
    unassigned_duty_positions: int
    deployment_completion_pct: float


class DashboardOut(BaseModel):
    summary_date: date
    post_id: Optional[uuid.UUID] = None
    cards: DashboardSummaryCards
    shift_summaries: List[ShiftSummaryItem]
    upcoming_leave: List[Dict[str, Any]]
    pending_roster_approvals: List[Dict[str, Any]]
    recent_activity: List[Dict[str, Any]]
    strength_by_rank: List[Dict[str, Any]]


class ImportRowOut(BaseModel):
    id: uuid.UUID
    row_index: int
    section_type: str
    raw_line: str
    detected_location: Optional[str] = None
    matched_location_id: Optional[uuid.UUID] = None
    detected_shift: Optional[str] = None
    matched_shift_id: Optional[uuid.UUID] = None
    detected_rank: Optional[str] = None
    detected_staff_name: Optional[str] = None
    matched_staff_id: Optional[uuid.UUID] = None
    detected_category: Optional[str] = None
    confidence_score: float
    is_uncertain: bool
    uncertain_fields: List[str]
    is_verified: bool
    verified_notes: Optional[str] = None


class ImportRowUpdate(BaseModel):
    section_type: Optional[str] = Field(
        default=None, pattern="^(assignment|leave|rest|sick|outstation)$"
    )
    matched_location_id: Optional[uuid.UUID] = None
    matched_shift_id: Optional[uuid.UUID] = None
    matched_staff_id: Optional[uuid.UUID] = None
    detected_category: Optional[str] = None
    is_verified: Optional[bool] = None
    verified_notes: Optional[str] = None


class ImportJobOut(BaseModel):
    id: uuid.UUID
    post_id: uuid.UUID
    uploaded_by: uuid.UUID
    original_filename: str
    mime_type: str
    file_size_bytes: int
    ocr_languages: str
    status: str
    detected_date: Optional[date] = None
    raw_text: Optional[str] = None
    confidence_avg: Optional[float] = None
    error_message: Optional[str] = None
    retention_expires_at: datetime
    created_roster_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime
    rows: List[ImportRowOut] = Field(default_factory=list)


class ImportCommitRequest(BaseModel):
    roster_date: date
    notes: Optional[str] = None


class AuditLogOut(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    username: Optional[str] = None
    user_full_name: Optional[str] = None
    post_id: Optional[uuid.UUID] = None
    post_code: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    metadata_json: Dict[str, Any]
    ip_address: Optional[str] = None
    created_at: datetime


class SystemSettingOut(BaseModel):
    key: str
    value_json: Dict[str, Any]
    description: Optional[str] = None
    updated_at: datetime


class SystemSettingUpdate(BaseModel):
    value_json: Dict[str, Any]
    description: Optional[str] = None
