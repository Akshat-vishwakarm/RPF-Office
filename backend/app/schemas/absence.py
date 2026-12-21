"""Schemas for Leave, Rest, Sick, Overstay, and Outstation Deployments."""

import uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class LeaveCreate(BaseModel):
    post_id: uuid.UUID
    staff_id: uuid.UUID
    category: str = Field(pattern="^(R|CR|CL|EL|ML|SICK|OVERSTAY|OTHER)$")
    custom_category_label: Optional[str] = Field(default=None, max_length=80)
    start_date: date
    end_date: date
    reason: Optional[str] = None
    auto_approve: bool = False

    @model_validator(mode="after")
    def check_dates(self) -> "LeaveCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date")
        return self


class LeaveUpdate(BaseModel):
    category: Optional[str] = Field(default=None, pattern="^(R|CR|CL|EL|ML|SICK|OVERSTAY|OTHER)$")
    custom_category_label: Optional[str] = Field(default=None, max_length=80)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    reason: Optional[str] = None


class LeaveActionRequest(BaseModel):
    remarks: Optional[str] = None


class LeaveOut(BaseModel):
    id: uuid.UUID
    post_id: uuid.UUID
    post_code: str
    staff_id: uuid.UUID
    staff_code: str
    staff_name: str
    rank_code: str
    category: str
    custom_category_label: Optional[str] = None
    start_date: date
    end_date: date
    reason: Optional[str] = None
    status: str
    created_by: uuid.UUID
    approved_by: Optional[uuid.UUID] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ExternalDeploymentCreate(BaseModel):
    post_id: uuid.UUID
    staff_id: uuid.UUID
    assignment_type: str = Field(
        pattern="^(training|security_aid|special_assignment|official_travel|other)$"
    )
    destination: str = Field(min_length=2, max_length=180)
    start_date: date
    end_date: date
    reference_no: Optional[str] = Field(default=None, max_length=100)
    status: str = Field(default="scheduled", pattern="^(scheduled|active|completed|cancelled)$")
    remarks: Optional[str] = None

    @model_validator(mode="after")
    def check_dates(self) -> "ExternalDeploymentCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date")
        return self


class ExternalDeploymentUpdate(BaseModel):
    assignment_type: Optional[str] = Field(
        default=None,
        pattern="^(training|security_aid|special_assignment|official_travel|other)$",
    )
    destination: Optional[str] = Field(default=None, min_length=2, max_length=180)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    reference_no: Optional[str] = Field(default=None, max_length=100)
    status: Optional[str] = Field(default=None, pattern="^(scheduled|active|completed|cancelled)$")
    remarks: Optional[str] = None


class ExternalDeploymentOut(BaseModel):
    id: uuid.UUID
    post_id: uuid.UUID
    post_code: str
    staff_id: uuid.UUID
    staff_code: str
    staff_name: str
    rank_code: str
    assignment_type: str
    destination: str
    start_date: date
    end_date: date
    reference_no: Optional[str] = None
    status: str
    remarks: Optional[str] = None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
