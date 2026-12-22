"""FastAPI dependencies for cookie session auth, CSRF protection, RBAC, and post scoping."""

import uuid
from typing import Callable, List, Set

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import constant_time_equals, hash_session_token
from app.models.auth import Role, User, UserSession
from app.models.mixins import utc_now
from app.models.register import Post
from app.schemas.auth import PostBriefOut, RoleOut, UserOut


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client:
        return (request.client.host or "")[:64]
    return ""


def get_user_permissions(user: User) -> Set[str]:
    perms: Set[str] = set()
    for role in user.roles:
        for perm in role.permissions:
            perms.add(perm.code)
    return perms


def serialize_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        can_access_all_posts=user.can_access_all_posts,
        preferred_language=user.preferred_language,
        last_login_at=user.last_login_at,
        roles=[RoleOut.model_validate(r) for r in user.roles],
        assigned_posts=[PostBriefOut.model_validate(p) for p in user.assigned_posts],
        permissions=sorted(get_user_permissions(user)),
    )


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
) -> tuple[UserSession, User]:
    settings = get_settings()
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    token_hash = hash_session_token(raw_token, settings.SECRET_KEY)
    session = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
    now = utc_now()
    if (
        not session
        or session.revoked_at is not None
        or session.expires_at <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid",
        )

    user = db.scalar(
        select(User)
        .options(
            selectinload(User.roles).selectinload(Role.permissions),
            selectinload(User.assigned_posts),
        )
        .where(User.id == session.user_id)
    )
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive",
        )

    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        csrf_header = request.headers.get("X-CSRF-Token", "")
        csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME, "")
        if (
            not csrf_header
            or not csrf_cookie
            or not constant_time_equals(csrf_header, csrf_cookie)
            or not constant_time_equals(csrf_header, session.csrf_token)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or missing CSRF token",
            )

    return session, user


def get_current_user(
    session_tuple: tuple[UserSession, User] = Depends(get_current_session),
) -> User:
    return session_tuple[1]


def require_permission(permission_code: str) -> Callable[[User], User]:
    def dependency(user: User = Depends(get_current_user)) -> User:
        if permission_code not in get_user_permissions(user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission_code}",
            )
        return user

    return dependency


def assert_post_access(db: Session, user: User, post_id: uuid.UUID) -> Post:
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="RPF post not found",
        )
    if not user.can_access_all_posts:
        allowed_ids = {p.id for p in user.assigned_posts}
        if post_id not in allowed_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-post access denied for your account",
            )
    return post


def get_accessible_posts(db: Session, user: User, active_only: bool = False) -> List[Post]:
    stmt = select(Post).order_by(Post.code.asc())
    if active_only:
        stmt = stmt.where(Post.is_active.is_(True))
    posts = list(db.scalars(stmt).all())
    if user.can_access_all_posts:
        return posts
    allowed_ids = {p.id for p in user.assigned_posts}
    return [p for p in posts if p.id in allowed_ids]
