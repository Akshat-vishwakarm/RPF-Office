"""Pydantic schemas for the Digital Duty Deployment Register."""

import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class OutstationItemSchema(BaseModel):
    serial: str = Field(max_length=16)
    text: str = Field(default="", max_length=1000)


class DutyEntrySchema(BaseModel):
    id: Optional[uuid.UUID] = None
    section: str = Field(pattern="^(main|additional)$")
    row_order: int = Field(ge=1)
    serial_label: str = Field(default="", max_length=16)
    beat_name: str = Field(min_length=1, max_length=180)
    beat_subtext: str = Field(default="", max_length=120)
    is_merged_shifts: bool = False
    is_outstation_list: bool = False
    shift_1_text: str = ""
    shift_2_text: str = ""
    shift_3_text: str = ""
    merged_text: str = ""
    outstation_items: List[OutstationItemSchema] = Field(default_factory=list)


class RestEntrySchema(BaseModel):
    id: Optional[uuid.UUID] = None
    row_order: int = Field(ge=1)
    serial_no: int = Field(ge=1)
    employee_name: str = ""
    type_period: str = ""
    from_to: str = ""


class LeaveEntrySchema(BaseModel):
    id: Optional[uuid.UUID] = None
    row_order: int = Field(ge=1)
    serial_no: int = Field(ge=1)
    employee_name: str = ""
    type_period: str = ""
    from_to: str = ""


class SickOverstayEntrySchema(BaseModel):
    id: Optional[uuid.UUID] = None
    row_order: int = Field(ge=1)
    serial_no: int = Field(ge=1)
    employee_name: str = ""
    status_period: str = ""
    from_to: str = ""


class StaffStrengthEntrySchema(BaseModel):
    id: Optional[uuid.UUID] = None
    row_order: int = Field(ge=1)
    particular_key: str = Field(min_length=1, max_length=40)
    particular_label: str = Field(min_length=1, max_length=80)
    ipf: Optional[int] = Field(default=None, ge=0)
    si: Optional[int] = Field(default=None, ge=0)
    asi: Optional[int] = Field(default=None, ge=0)
    hc: Optional[int] = Field(default=None, ge=0)
    ct: Optional[int] = Field(default=None, ge=0)
    total: Optional[int] = Field(default=None, ge=0)


class DailySheetCreateRequest(BaseModel):
    post_id: uuid.UUID
    duty_date: date


class DailySheetPayloadBase(BaseModel):
    header_title: str = Field(min_length=3, max_length=255)
    office_designation: str = Field(min_length=1, max_length=150)
    night_shift_label: str = Field(min_length=1, max_length=80)
    night_shift_date_label: str = Field(default="", max_length=80)
    morning_shift_label: str = Field(min_length=1, max_length=80)
    evening_shift_label: str = Field(min_length=1, max_length=80)
    duty_entries: List[DutyEntrySchema]
    rest_entries: List[RestEntrySchema]
    leave_entries: List[LeaveEntrySchema]
    sick_entries: List[SickOverstayEntrySchema]
    strength_entries: List[StaffStrengthEntrySchema]


class DailySheetSaveRequest(DailySheetPayloadBase):
    version: int = Field(ge=1)


class DailySheetSubmitRequest(BaseModel):
    lang: str = Field(default="en", pattern="^(en|hi|mr)$")
    sheet_data: Optional[DailySheetSaveRequest] = None


class DailySheetReviseRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)
    lang: str = Field(default="en", pattern="^(en|hi|mr)$")
    sheet_data: DailySheetSaveRequest


class ReconciliationReport(BaseModel):
    has_warning: bool
    warnings: List[str] = Field(default_factory=list)


class SheetRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    revision_no: int
    reason: str
    actor_id: uuid.UUID
    actor_username: Optional[str] = None
    snapshot_json: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class DailySheetSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    post_id: uuid.UUID
    post_code: str
    post_name: str
    duty_date: date
    day_name: str
    status: str
    version: int
    current_revision_no: int
    reconciliation_warning: bool
    is_demo_data: bool = False
    created_by: uuid.UUID
    created_by_name: str
    submitted_by: Optional[uuid.UUID] = None
    submitted_by_name: Optional[str] = None
    submitted_at: Optional[datetime] = None
    excel_filename: Optional[str] = None
    excel_status: str
    excel_error: Optional[str] = None
    excel_generated_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class DailySheetOut(DailySheetSummaryOut):
    header_title: str
    office_designation: str
    night_shift_label: str
    night_shift_date_label: str
    morning_shift_label: str
    evening_shift_label: str
    duty_entries: List[DutyEntrySchema]
    rest_entries: List[RestEntrySchema]
    leave_entries: List[LeaveEntrySchema]
    sick_entries: List[SickOverstayEntrySchema]
    strength_entries: List[StaffStrengthEntrySchema]
    revisions: List[SheetRevisionOut] = Field(default_factory=list)
    reconciliation: ReconciliationReport


class SheetLookupOut(BaseModel):
    exists: bool
    sheet_id: Optional[uuid.UUID] = None
    status: Optional[str] = None
    day_name: str


class CalculateStrengthRequest(BaseModel):
    strength_entries: List[StaffStrengthEntrySchema]
