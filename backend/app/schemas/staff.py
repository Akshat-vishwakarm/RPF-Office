"""Pydantic schemas for employee name search and 7-day floating duty history."""

from datetime import date
import uuid
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class StaffSuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    post_id: uuid.UUID
    employee_code: Optional[str] = None
    full_name: str
    rank: str
    is_demo_data: bool = False


class DutyHistoryRecordOut(BaseModel):
    duty_date: date
    day_name: str
    shift_category: str  # night | morning | evening | special | outstation | rest | leave | sick
    shift_label: str
    duty_location: str
    status_key: str  # assigned | rest | leave | sick | overstay | outstation
    detail_text: str = ""
    crosses_midnight: bool = False


class DutyHistorySummaryOut(BaseModel):
    total_duty_days: int
    night_shifts: int
    morning_shifts: int
    evening_shifts: int
    rest_days: int
    leave_days: int
    sick_days: int
    outstation_days: int


class StaffDutyHistoryOut(BaseModel):
    employee_id: Optional[uuid.UUID] = None
    employee_code: Optional[str] = None
    employee_name: str
    rank: Optional[str] = None
    reference_date: date
    window_start: date
    window_end: date
    days: int
    has_history: bool
    is_demo_data: bool = False
    summary: DutyHistorySummaryOut
    records: List[DutyHistoryRecordOut]
