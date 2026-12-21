"""Roster, manual duty assignment, approval history, and revision snapshot models."""

import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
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


class Roster(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Daily duty deployment roster for a specific RPF post and date."""

    __tablename__ = "rosters"
    __table_args__ = (
        UniqueConstraint("post_id", "roster_date", name="uq_rosters_post_date"),
        CheckConstraint(
            "status IN ('draft', 'submitted', 'returned', 'approved', 'published', 'archived')",
            name="ck_rosters_status",
        ),
        CheckConstraint("version >= 1", name="ck_rosters_version_pos"),
        Index("ix_rosters_post_date_status", "post_id", "roster_date", "status"),
    )

    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    roster_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="draft", nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    current_revision_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    submitted_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    published_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    assignments: Mapped[List["Assignment"]] = relationship(
        back_populates="roster",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    approvals: Mapped[List["RosterApproval"]] = relationship(
        back_populates="roster",
        cascade="all, delete-orphan",
        order_by="RosterApproval.created_at.desc()",
    )
    revisions: Mapped[List["RosterRevision"]] = relationship(
        back_populates="roster",
        cascade="all, delete-orphan",
        order_by="RosterRevision.revision_no.desc()",
    )


class Assignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Manual assignment of an RPF staff member to a duty location and shift."""

    __tablename__ = "assignments"
    __table_args__ = (
        UniqueConstraint(
            "roster_id",
            "duty_location_id",
            "shift_id",
            "staff_id",
            name="uq_assignment_unique_slot",
        ),
        CheckConstraint(
            "source_type IN ('manual', 'ocr_verified')",
            name="ck_assignments_source_type",
        ),
        Index("ix_assignments_staff_date", "staff_id", "roster_date"),
        Index("ix_assignments_post_date", "post_id", "roster_date"),
    )

    roster_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rosters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    roster_date: Mapped[date] = mapped_column(Date, nullable=False)
    duty_location_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("duty_locations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    shift_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shifts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    staff_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staff.id", ondelete="RESTRICT"),
        nullable=False,
    )
    slot_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(String(24), default="manual", nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    updated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    roster: Mapped["Roster"] = relationship(back_populates="assignments")


class RosterApproval(UUIDPrimaryKeyMixin, Base):
    """Workflow audit trail for roster submission, return, approval, publication, and revision."""

    __tablename__ = "roster_approvals"
    __table_args__ = (
        CheckConstraint(
            "action IN ('submitted', 'returned', 'approved', 'published', 'archived', 'revised')",
            name="ck_roster_approvals_action",
        ),
        Index("ix_roster_approvals_roster_created", "roster_id", "created_at"),
    )

    roster_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rosters.id", ondelete="CASCADE"),
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    from_status: Mapped[str] = mapped_column(String(24), nullable=False)
    to_status: Mapped[str] = mapped_column(String(24), nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    roster: Mapped["Roster"] = relationship(back_populates="approvals")


class RosterRevision(UUIDPrimaryKeyMixin, Base):
    """Immutable snapshot created whenever a published roster is revised."""

    __tablename__ = "roster_revisions"
    __table_args__ = (
        UniqueConstraint("roster_id", "revision_no", name="uq_roster_revision_no"),
    )

    roster_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rosters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    revision_no: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    changed_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    snapshot_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    roster: Mapped["Roster"] = relationship(back_populates="revisions")
