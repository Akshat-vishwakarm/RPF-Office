"""Audit logs, OCR import jobs, parsed import rows, and configurable system settings."""

import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class AuditLog(UUIDPrimaryKeyMixin, Base):
    """Append-only administrative audit log entry."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_created_at", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_post_created", "post_id", "created_at"),
    )

    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    post_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ImportJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """OCR paper duty chart import job tracking preprocessing and manual verification."""

    __tablename__ = "import_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('uploaded', 'processed', 'verified', 'committed', 'failed')",
            name="ck_import_jobs_status",
        ),
        Index("ix_import_jobs_post_created", "post_id", "created_at"),
    )

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(512), nullable=False)
    preprocessed_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    ocr_languages: Mapped[str] = mapped_column(String(40), default="eng+hin+mar", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="uploaded", nullable=False)
    detected_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence_avg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retention_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_roster_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rosters.id", ondelete="SET NULL"),
        nullable=True,
    )

    rows: Mapped[List["RosterImportRow"]] = relationship(
        back_populates="import_job",
        cascade="all, delete-orphan",
        order_by="RosterImportRow.row_index.asc()",
        lazy="selectin",
    )


class RosterImportRow(UUIDPrimaryKeyMixin, Base):
    """Individual extracted and human-verifiable row from an OCR import job."""

    __tablename__ = "roster_import_rows"
    __table_args__ = (
        CheckConstraint(
            "section_type IN ('assignment', 'leave', 'rest', 'sick', 'outstation')",
            name="ck_import_row_section",
        ),
    )

    import_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("import_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_index: Mapped[int] = mapped_column(Integer, nullable=False)
    section_type: Mapped[str] = mapped_column(String(24), default="assignment", nullable=False)
    raw_line: Mapped[str] = mapped_column(Text, nullable=False)
    detected_location: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    matched_location_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("duty_locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    detected_shift: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    matched_shift_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shifts.id", ondelete="SET NULL"),
        nullable=True,
    )
    detected_rank: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    detected_staff_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    matched_staff_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staff.id", ondelete="SET NULL"),
        nullable=True,
    )
    detected_category: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_uncertain: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    uncertain_fields: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    import_job: Mapped["ImportJob"] = relationship(back_populates="rows")


class SystemSetting(UUIDPrimaryKeyMixin, Base):
    """Application-wide configurable administrative policy settings."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    value_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )
