"""FastAPI dependencies for session authentication, CSRF validation, RBAC, and post-scoping."""

import uuid
from datetime import datetime, timezone
from typing import Callable, Iterable, Set

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import constant_time_equals, hash_session_token
from app.models.auth import User, UserSession


class CurrentUserContext:
    """Resolved authenticated user with cached roles, permissions, and authorized post IDs."""

    def __init__(self, user: User, session: UserSession) -> None:
        self.user = user
        self.session = session
        self.role_codes: Set[str] = {r.code for r in user.roles}
        self.permission_codes: Set[str] = {
            p.code for r in user.roles for p in r.permissions
        }
        self.post_ids: Set[uuid.UUID] = {p.id for p in user.assigned_posts}
        if user.primary_post_id:
            self.post_ids.add(user.primary_post_id)

    @property
    def id(self) -> uuid.UUID:
        return self.user.id

    def has_permission(self, permission_code: str) -> bool:
        return permission_code in self.permission_codes

    def can_access_post(self, post_id: uuid.UUID) -> bool:
        if self.user.can_access_all_posts or "admin" in self.role_codes:
            return True
        return post_id in self.post_ids


def get_current_user_context(
    request: Request,
    db: Session = Depends(get_db),
) -> CurrentUserContext:
    """Authenticate request from HttpOnly session cookie and enforce CSRF on state changes."""
    settings = get_settings()
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    token_hash = hash_session_token(raw_token, settings.SECRET_KEY)
    now = datetime.now(timezone.utc)
    session_row = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == token_hash,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
    )
    if not session_row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid",
        )

    user = db.get(User, session_row.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or unavailable",
        )

    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        csrf_header = request.headers.get("X-CSRF-Token", "")
        csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME, "")
        if (
            not csrf_header
            or not csrf_cookie
            or not constant_time_equals(csrf_header, session_row.csrf_token)
            or not constant_time_equals(csrf_cookie, session_row.csrf_token)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed",
            )

    return CurrentUserContext(user=user, session=session_row)


def require_permissions(*required: str) -> Callable[[CurrentUserContext], CurrentUserContext]:
    """Dependency factory enforcing one or more RBAC permissions."""

    def _checker(ctx: CurrentUserContext = Depends(get_current_user_context)) -> CurrentUserContext:
        missing = [perm for perm in required if not ctx.has_permission(perm)]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions: missing {', '.join(missing)}",
            )
        return ctx

    return _checker


def require_any_permission(required: Iterable[str]) -> Callable[[CurrentUserContext], CurrentUserContext]:
    """Dependency factory enforcing that the user holds at least one of the listed permissions."""
    required_list = list(required)

    def _checker(ctx: CurrentUserContext = Depends(get_current_user_context)) -> CurrentUserContext:
        if not any(ctx.has_permission(perm) for perm in required_list):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return ctx

    return _checker


def ensure_post_access(ctx: CurrentUserContext, post_id: uuid.UUID) -> None:
    """Prevent IDOR and unauthorized cross-post data access."""
    if not ctx.can_access_post(post_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for the requested RPF post",
        )
