"""Leave, Rest, Sick, Overstay, and Outstation/Special Deployment models."""

import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class LeaveRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Leave, Rest, Compensatory Rest, Sick, and Overstay records."""

    __tablename__ = "leave_records"
    __table_args__ = (
        CheckConstraint(
            "category IN ('R', 'CR', 'CL', 'EL', 'ML', 'SICK', 'OVERSTAY', 'OTHER')",
            name="ck_leave_category",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'cancelled')",
            name="ck_leave_status",
        ),
        CheckConstraint("end_date >= start_date", name="ck_leave_dates_valid"),
        Index("ix_leave_post_dates", "post_id", "start_date", "end_date"),
        Index("ix_leave_staff_dates", "staff_id", "start_date", "end_date"),
    )

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    staff_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staff.id", ondelete="RESTRICT"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    custom_category_label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class ExternalDeployment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Outstation and special duty assignments outside regular local beats."""

    __tablename__ = "external_deployments"
    __table_args__ = (
        CheckConstraint(
            "assignment_type IN ('training', 'security_aid', 'special_assignment', 'official_travel', 'other')",
            name="ck_ext_deploy_type",
        ),
        CheckConstraint(
            "status IN ('scheduled', 'active', 'completed', 'cancelled')",
            name="ck_ext_deploy_status",
        ),
        CheckConstraint("end_date >= start_date", name="ck_ext_deploy_dates_valid"),
        Index("ix_ext_deploy_post_dates", "post_id", "start_date", "end_date"),
        Index("ix_ext_deploy_staff_dates", "staff_id", "start_date", "end_date"),
    )

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    staff_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staff.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assignment_type: Mapped[str] = mapped_column(String(32), nullable=False)
    destination: Mapped[str] = mapped_column(String(180), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reference_no: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="scheduled", nullable=False, index=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
