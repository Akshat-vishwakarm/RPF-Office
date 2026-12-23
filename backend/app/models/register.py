"""Digital Duty Register relational models matching the official paper register."""

import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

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
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class Post(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """RPF Post configuration."""

    __tablename__ = "posts"

    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    office_designation: Mapped[str] = mapped_column(String(120), nullable=False, default="IPF - HQ")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DailySheet(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Unique daily digital duty deployment register per (post_id, duty_date)."""

    __tablename__ = "daily_sheets"
    __table_args__ = (
        UniqueConstraint("post_id", "duty_date", name="uq_daily_sheets_post_date"),
        CheckConstraint("status IN ('draft', 'submitted', 'revised')", name="ck_daily_sheets_status"),
        CheckConstraint("excel_status IN ('none', 'generated', 'failed')", name="ck_daily_sheets_excel_status"),
        CheckConstraint("version >= 1", name="ck_daily_sheets_version_pos"),
        Index("ix_daily_sheets_post_date", "post_id", "duty_date"),
    )

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="RESTRICT"), nullable=False
    )
    duty_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    day_name: Mapped[str] = mapped_column(String(24), nullable=False)
    header_title: Mapped[str] = mapped_column(String(255), nullable=False)
    office_designation: Mapped[str] = mapped_column(String(150), nullable=False)
    night_shift_label: Mapped[str] = mapped_column(String(80), nullable=False, default="19:00 TO 07:00")
    night_shift_date_label: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    morning_shift_label: Mapped[str] = mapped_column(String(80), nullable=False, default="07:00 TO 15:00")
    evening_shift_label: Mapped[str] = mapped_column(String(80), nullable=False, default="15:00 TO 23:00")

    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_revision_no: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reconciliation_warning: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    submitted_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    excel_file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    excel_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    excel_status: Mapped[str] = mapped_column(String(20), nullable=False, default="none")
    excel_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    excel_generated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    post: Mapped["Post"] = relationship(lazy="joined")
    duty_entries: Mapped[List["DutyEntry"]] = relationship(
        back_populates="sheet",
        cascade="all, delete-orphan",
        order_by="DutyEntry.row_order.asc()",
        lazy="selectin",
    )
    rest_entries: Mapped[List["RestEntry"]] = relationship(
        back_populates="sheet",
        cascade="all, delete-orphan",
        order_by="RestEntry.row_order.asc()",
        lazy="selectin",
    )
    leave_entries: Mapped[List["LeaveEntry"]] = relationship(
        back_populates="sheet",
        cascade="all, delete-orphan",
        order_by="LeaveEntry.row_order.asc()",
        lazy="selectin",
    )
    sick_entries: Mapped[List["SickOverstayEntry"]] = relationship(
        back_populates="sheet",
        cascade="all, delete-orphan",
        order_by="SickOverstayEntry.row_order.asc()",
        lazy="selectin",
    )
    strength_entries: Mapped[List["StaffStrengthEntry"]] = relationship(
        back_populates="sheet",
        cascade="all, delete-orphan",
        order_by="StaffStrengthEntry.row_order.asc()",
        lazy="selectin",
    )
    revisions: Mapped[List["SheetRevision"]] = relationship(
        back_populates="sheet",
        cascade="all, delete-orphan",
        order_by="SheetRevision.revision_no.desc()",
        lazy="selectin",
    )


class DutyEntry(UUIDPrimaryKeyMixin, Base):
    """Left-block rows (Section A main duties 1-12 + Section B additional & outstation duties)."""

    __tablename__ = "duty_entries"
    __table_args__ = (
        CheckConstraint("section IN ('main', 'additional')", name="ck_duty_entries_section"),
        Index("ix_duty_entries_sheet_order", "sheet_id", "row_order"),
    )

    sheet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("daily_sheets.id", ondelete="CASCADE"), nullable=False
    )
    section: Mapped[str] = mapped_column(String(20), nullable=False)
    row_order: Mapped[int] = mapped_column(Integer, nullable=False)
    serial_label: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    beat_name: Mapped[str] = mapped_column(String(180), nullable=False)
    beat_subtext: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    is_merged_shifts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_outstation_list: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    shift_1_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    shift_2_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    shift_3_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    merged_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    outstation_items: Mapped[List[Dict[str, str]]] = mapped_column(JSONB, nullable=False, default=list)

    sheet: Mapped["DailySheet"] = relationship(back_populates="duty_entries")


class RestEntry(UUIDPrimaryKeyMixin, Base):
    """Right-hand Section C: REST + CR + GH rows."""

    __tablename__ = "rest_entries"

    sheet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("daily_sheets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_order: Mapped[int] = mapped_column(Integer, nullable=False)
    serial_no: Mapped[int] = mapped_column(Integer, nullable=False)
    employee_name: Mapped[str] = mapped_column(Text, nullable=False, default="")
    type_period: Mapped[str] = mapped_column(Text, nullable=False, default="")
    from_to: Mapped[str] = mapped_column(Text, nullable=False, default="")

    sheet: Mapped["DailySheet"] = relationship(back_populates="rest_entries")


class LeaveEntry(UUIDPrimaryKeyMixin, Base):
    """Right-hand Section D: LEAVE rows."""

    __tablename__ = "leave_entries"

    sheet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("daily_sheets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_order: Mapped[int] = mapped_column(Integer, nullable=False)
    serial_no: Mapped[int] = mapped_column(Integer, nullable=False)
    employee_name: Mapped[str] = mapped_column(Text, nullable=False, default="")
    type_period: Mapped[str] = mapped_column(Text, nullable=False, default="")
    from_to: Mapped[str] = mapped_column(Text, nullable=False, default="")

    sheet: Mapped["DailySheet"] = relationship(back_populates="leave_entries")


class SickOverstayEntry(UUIDPrimaryKeyMixin, Base):
    """Right-hand Section E: SICK / OVERSTAY rows."""

    __tablename__ = "sick_overstay_entries"

    sheet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("daily_sheets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_order: Mapped[int] = mapped_column(Integer, nullable=False)
    serial_no: Mapped[int] = mapped_column(Integer, nullable=False)
    employee_name: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status_period: Mapped[str] = mapped_column(Text, nullable=False, default="")
    from_to: Mapped[str] = mapped_column(Text, nullable=False, default="")

    sheet: Mapped["DailySheet"] = relationship(back_populates="sick_entries")


class StaffStrengthEntry(UUIDPrimaryKeyMixin, Base):
    """Bottom Section F: Staff Strength Summary rows."""

    __tablename__ = "staff_strength_entries"

    sheet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("daily_sheets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_order: Mapped[int] = mapped_column(Integer, nullable=False)
    particular_key: Mapped[str] = mapped_column(String(40), nullable=False)
    particular_label: Mapped[str] = mapped_column(String(80), nullable=False)
    ipf: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    si: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    asi: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    hc: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ct: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    sheet: Mapped["DailySheet"] = relationship(back_populates="strength_entries")


class SheetRevision(UUIDPrimaryKeyMixin, Base):
    """Immutable revision history recorded when revising a submitted sheet."""

    __tablename__ = "sheet_revisions"

    sheet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("daily_sheets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision_no: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    snapshot_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    sheet: Mapped["DailySheet"] = relationship(back_populates="revisions")


class StaffMember(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Post-scoped RPF employee directory for name detection & duty history disambiguation."""

    __tablename__ = "staff_members"
    __table_args__ = (
        UniqueConstraint("post_id", "employee_code", name="uq_staff_members_post_code"),
        Index(
            "ix_staff_members_post_norm_name",
            "post_id",
            "normalized_name",
            postgresql_ops={"normalized_name": "varchar_pattern_ops"},
        ),
        Index("ix_staff_members_emp_code", "employee_code"),
    )

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="RESTRICT"), nullable=False
    )
    employee_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(160), nullable=False)
    rank: Mapped[str] = mapped_column(String(24), nullable=False, default="CT")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)

    post: Mapped["Post"] = relationship(lazy="joined")


class AuditLog(UUIDPrimaryKeyMixin, Base):
    """Append-only operational audit trail."""

    __tablename__ = "audit_logs"

    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    post_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True
    )
    sheet_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("daily_sheets.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
