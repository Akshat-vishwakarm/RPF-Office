"""Schemas for RPF Posts, Ranks, Staff, Duty Locations, and Shifts."""

import uuid
from datetime import date, datetime, time
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class PostCreate(BaseModel):
    code: str = Field(min_length=2, max_length=24, pattern="^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=150)
    division: Optional[str] = Field(default=None, max_length=100)
    sanctioned_strength: int = Field(default=0, ge=0, le=5000)
    address: Optional[str] = None
    is_active: bool = True


class PostUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    division: Optional[str] = Field(default=None, max_length=100)
    sanctioned_strength: Optional[int] = Field(default=None, ge=0, le=5000)
    address: Optional[str] = None
    is_active: Optional[bool] = None


class PostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    division: Optional[str] = None
    sanctioned_strength: int
    address: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RankCreate(BaseModel):
    code: str = Field(min_length=1, max_length=24)
    name: str = Field(min_length=2, max_length=100)
    hierarchy_order: int = Field(default=100, ge=1, le=999)
    is_active: bool = True


class RankUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    hierarchy_order: Optional[int] = Field(default=None, ge=1, le=999)
    is_active: Optional[bool] = None


class RankOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    hierarchy_order: int
    is_active: bool


class StaffCreate(BaseModel):
    employee_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=150)
    rank_id: uuid.UUID
    post_id: uuid.UUID
    status: str = Field(default="active", pattern="^(active|inactive|suspended|transferred)$")
    phone: Optional[str] = Field(default=None, max_length=32)
    email: Optional[EmailStr] = None
    emergency_contact: Optional[str] = Field(default=None, max_length=150)
    joining_date: Optional[date] = None
    notes: Optional[str] = None


class StaffUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    rank_id: Optional[uuid.UUID] = None
    post_id: Optional[uuid.UUID] = None
    status: Optional[str] = Field(default=None, pattern="^(active|inactive|suspended|transferred)$")
    phone: Optional[str] = Field(default=None, max_length=32)
    email: Optional[EmailStr] = None
    emergency_contact: Optional[str] = Field(default=None, max_length=150)
    joining_date: Optional[date] = None
    notes: Optional[str] = None


class StaffOut(BaseModel):
    id: uuid.UUID
    employee_code: str
    full_name: str
    rank_id: uuid.UUID
    rank_code: str
    rank_name: str
    post_id: uuid.UUID
    post_code: str
    post_name: str
    status: str
    phone: Optional[str] = None
    email: Optional[str] = None
    emergency_contact: Optional[str] = None
    joining_date: Optional[date] = None
    deactivated_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class StaffDutyHistoryItem(BaseModel):
    assignment_id: uuid.UUID
    roster_id: uuid.UUID
    roster_date: date
    roster_status: str
    post_code: str
    location_name: str
    shift_name: str
    shift_start: time
    shift_end: time
    notes: Optional[str] = None


class StaffLeaveHistoryItem(BaseModel):
    id: uuid.UUID
    category: str
    custom_category_label: Optional[str] = None
    start_date: date
    end_date: date
    status: str
    reason: Optional[str] = None
    created_at: datetime


class StaffDetailOut(StaffOut):
    duty_history: List[StaffDutyHistoryItem] = Field(default_factory=list)
    leave_history: List[StaffLeaveHistoryItem] = Field(default_factory=list)
    outstation_history: List[dict] = Field(default_factory=list)


class DutyLocationCreate(BaseModel):
    post_id: uuid.UUID
    code: Optional[str] = Field(default=None, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = None
    default_required_staff: int = Field(default=1, ge=0, le=50)
    sort_order: int = Field(default=100, ge=0, le=9999)
    is_active: bool = True


class DutyLocationUpdate(BaseModel):
    code: Optional[str] = Field(default=None, max_length=32)
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = None
    default_required_staff: Optional[int] = Field(default=None, ge=0, le=50)
    sort_order: Optional[int] = Field(default=None, ge=0, le=9999)
    is_active: Optional[bool] = None


class DutyLocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    post_id: uuid.UUID
    code: Optional[str] = None
    name: str
    description: Optional[str] = None
    default_required_staff: int
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ShiftCreate(BaseModel):
    post_id: uuid.UUID
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=100)
    start_time: time
    end_time: time
    min_rest_hours: int = Field(default=8, ge=0, le=48)
    sort_order: int = Field(default=10, ge=0, le=9999)
    is_active: bool = True


class ShiftUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    min_rest_hours: Optional[int] = Field(default=None, ge=0, le=48)
    sort_order: Optional[int] = Field(default=None, ge=0, le=9999)
    is_active: Optional[bool] = None


class ShiftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    post_id: uuid.UUID
    code: str
    name: str
    start_time: time
    end_time: time
    crosses_midnight: bool
    duration_minutes: int
    min_rest_hours: int
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
