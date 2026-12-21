"""ORM model exports for Alembic autogenerate and application imports."""

from app.core.database import Base
from app.models.absence import ExternalDeployment, LeaveRecord
from app.models.auth import (
    Permission,
    Role,
    RolePermission,
    User,
    UserPost,
    UserPreference,
    UserRole,
    UserSession,
)
from app.models.organization import DutyLocation, Post, Rank, Shift, Staff
from app.models.roster import Assignment, Roster, RosterApproval, RosterRevision
from app.models.system import AuditLog, ImportJob, RosterImportRow, SystemSetting

__all__ = [
    "Base",
    "Role",
    "Permission",
    "RolePermission",
    "UserRole",
    "UserPost",
    "User",
    "UserSession",
    "UserPreference",
    "Post",
    "Rank",
    "Staff",
    "DutyLocation",
    "Shift",
    "Roster",
    "Assignment",
    "RosterApproval",
    "RosterRevision",
    "LeaveRecord",
    "ExternalDeployment",
    "AuditLog",
    "ImportJob",
    "RosterImportRow",
    "SystemSetting",
]
