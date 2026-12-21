"""Organizational models: RPF Posts, Ranks, Staff, Duty Locations, and Shifts."""

import uuid
from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Post(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """RPF Post or Outpost unit."""

    __tablename__ = "posts"
    __table_args__ = (
        CheckConstraint("sanctioned_strength >= 0", name="ck_posts_sanctioned_nonneg"),
    )

    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    division: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sanctioned_strength: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)


class Rank(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable RPF Rank table (e.g., IPF, SI, ASI, HC, CT)."""

    __tablename__ = "ranks"

    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    hierarchy_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Staff(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """RPF personnel record supporting soft deactivation and multi-post association."""

    __tablename__ = "staff"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'inactive', 'suspended', 'transferred')",
            name="ck_staff_status",
        ),
        Index("ix_staff_post_status", "post_id", "status"),
    )

    employee_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    rank_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ranks.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    emergency_contact: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    joining_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    deactivated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    rank: Mapped["Rank"] = relationship(lazy="joined")
    post: Mapped["Post"] = relationship(lazy="joined")


class DutyLocation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable duty beat or point within a post."""

    __tablename__ = "duty_locations"
    __table_args__ = (
        UniqueConstraint("post_id", "name", name="uq_duty_locations_post_name"),
        CheckConstraint("default_required_staff >= 0", name="ck_duty_locations_req_nonneg"),
        Index("ix_duty_locations_post_active", "post_id", "is_active"),
    )

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    default_required_staff: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    post: Mapped["Post"] = relationship(lazy="joined")


class Shift(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable post-specific shift definition supporting midnight crossing."""

    __tablename__ = "shifts"
    __table_args__ = (
        UniqueConstraint("post_id", "code", name="uq_shifts_post_code"),
        CheckConstraint("duration_minutes > 0 AND duration_minutes <= 1440", name="ck_shifts_duration_range"),
        CheckConstraint("min_rest_hours >= 0 AND min_rest_hours <= 48", name="ck_shifts_min_rest_range"),
        Index("ix_shifts_post_active", "post_id", "is_active"),
    )

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    crosses_midnight: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    min_rest_hours: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    post: Mapped["Post"] = relationship(lazy="joined")
