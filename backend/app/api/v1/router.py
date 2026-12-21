"""Unified API v1 router registration."""

from fastapi import APIRouter

from app.api.v1 import (
    assignments,
    audit_logs,
    auth,
    dashboard,
    duty_locations,
    external_deployments,
    imports,
    leave,
    posts,
    reports,
    roles,
    rosters,
    settings,
    shifts,
    staff,
    users,
)

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(auth.router)
api_v1_router.include_router(dashboard.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(roles.router)
api_v1_router.include_router(posts.router)
api_v1_router.include_router(staff.router)
api_v1_router.include_router(duty_locations.router)
api_v1_router.include_router(shifts.router)
api_v1_router.include_router(rosters.router)
api_v1_router.include_router(assignments.router)
api_v1_router.include_router(leave.router)
api_v1_router.include_router(external_deployments.router)
api_v1_router.include_router(imports.router)
api_v1_router.include_router(reports.router)
api_v1_router.include_router(audit_logs.router)
api_v1_router.include_router(settings.router)


@api_v1_router.get("/health", tags=["Health"])
def health_check() -> dict:
    """Service liveness endpoint."""
    return {"status": "ok"}
