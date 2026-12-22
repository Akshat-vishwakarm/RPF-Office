"""Role and permission catalog for RPF Desk RBAC."""

from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class PermissionDef:
    code: str
    module: str
    description: str


@dataclass(frozen=True)
class RoleDef:
    code: str
    name: str
    description: str
    permissions: Tuple[str, ...]


PERMISSIONS: List[PermissionDef] = [
    PermissionDef("sheets.view", "sheets", "View daily and historical duty sheets for assigned posts"),
    PermissionDef("sheets.create", "sheets", "Create new daily duty sheets for assigned posts"),
    PermissionDef("sheets.edit_draft", "sheets", "Edit draft daily duty sheets"),
    PermissionDef("sheets.submit", "sheets", "Submit and generate Excel for completed duty sheets"),
    PermissionDef("sheets.revise", "sheets", "Create authorized revisions of submitted sheets"),
    PermissionDef("sheets.export", "sheets", "Download Excel and PDF exports of duty sheets"),
    PermissionDef("posts.view", "posts", "View RPF posts accessible to user"),
    PermissionDef("posts.manage", "posts", "Create and update RPF posts"),
    PermissionDef("users.manage", "users", "Create, update, deactivate users and assign roles/posts"),
    PermissionDef("audit.view", "audit", "View operational audit history logs"),
    PermissionDef("settings.manage", "settings", "Update user or application settings"),
]

ROLES: List[RoleDef] = [
    RoleDef(
        code="admin",
        name="Administrator",
        description="Full administrative control across posts, users, sheets, and audit logs",
        permissions=(
            "sheets.view",
            "sheets.create",
            "sheets.edit_draft",
            "sheets.submit",
            "sheets.revise",
            "sheets.export",
            "posts.view",
            "posts.manage",
            "users.manage",
            "audit.view",
            "settings.manage",
        ),
    ),
    RoleDef(
        code="approver",
        name="IPF / Authorized Approver",
        description="Create, edit, submit, revise, and export duty sheets plus audit review",
        permissions=(
            "sheets.view",
            "sheets.create",
            "sheets.edit_draft",
            "sheets.submit",
            "sheets.revise",
            "sheets.export",
            "posts.view",
            "audit.view",
            "settings.manage",
        ),
    ),
    RoleDef(
        code="duty_officer",
        name="Duty Officer",
        description="Create, edit drafts, submit daily duty sheets, and export assigned post registers",
        permissions=(
            "sheets.view",
            "sheets.create",
            "sheets.edit_draft",
            "sheets.submit",
            "sheets.export",
            "posts.view",
            "settings.manage",
        ),
    ),
    RoleDef(
        code="viewer",
        name="Viewer",
        description="Read-only access to submitted/published duty sheets and exports",
        permissions=(
            "sheets.view",
            "sheets.export",
            "posts.view",
            "settings.manage",
        ),
    ),
]

ROLE_MAP: Dict[str, RoleDef] = {role.code: role for role in ROLES}
