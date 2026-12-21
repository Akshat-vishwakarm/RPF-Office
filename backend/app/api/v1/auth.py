"""Authentication, session lifecycle, and per-user language preference endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, get_current_user_context
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    needs_rehash,
    session_expiry_utc,
    verify_password,
)
from app.middleware.rate_limit import SlidingWindowRateLimiter, client_ip_from_request
from app.models.auth import User, UserPreference, UserSession
from app.schemas.auth import AuthUserOut, LoginRequest, PostSummary, UserPreferenceOut, UserPreferenceUpdate
from app.schemas.common import MessageResponse
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])

_settings = get_settings()
login_rate_limiter = SlidingWindowRateLimiter(
    max_attempts=_settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS,
    window_seconds=_settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
)


def _build_auth_user_out(ctx: CurrentUserContext) -> AuthUserOut:
    u = ctx.user
    posts = [
        PostSummary.model_validate(p)
        for p in sorted(u.assigned_posts, key=lambda x: x.code)
    ]
    return AuthUserOut(
        id=u.id,
        username=u.username,
        email=u.email,
        full_name=u.full_name,
        is_active=u.is_active,
        can_access_all_posts=u.can_access_all_posts,
        primary_post_id=u.primary_post_id,
        roles=sorted(ctx.role_codes),
        permissions=sorted(ctx.permission_codes),
        posts=posts,
        preference=UserPreferenceOut.model_validate(u.preference) if u.preference else None,
        csrf_token=ctx.session.csrf_token,
    )


@router.post("/login", response_model=AuthUserOut)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthUserOut:
    """Authenticate user credentials with Argon2id and issue HttpOnly session + CSRF cookies."""
    settings = get_settings()
    ip = client_ip_from_request(request)
    rate_key = f"{ip}:{payload.username.lower()}"
    login_rate_limiter.check_and_record(rate_key)

    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if not user or not verify_password(payload.password, user.password_hash):
        if user:
            user.failed_login_count += 1
        record_audit_log(
            db,
            action="auth.login_failed",
            entity_type="user",
            entity_id=user.id if user else None,
            user_id=user.id if user else None,
            metadata={"username": payload.username, "reason": "invalid_credentials"},
            ip_address=ip,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if not user.is_active:
        record_audit_log(
            db,
            action="auth.login_failed",
            entity_type="user",
            entity_id=user.id,
            user_id=user.id,
            metadata={"username": user.username, "reason": "inactive_account"},
            ip_address=ip,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact an administrator.",
        )

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    user.failed_login_count = 0
    user.last_login_at = datetime.now(timezone.utc)

    raw_token = generate_session_token()
    csrf_token = generate_csrf_token()
    session_row = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_token, settings.SECRET_KEY),
        csrf_token=csrf_token,
        ip_address=ip,
        user_agent=(request.headers.get("User-Agent") or "")[:255],
        expires_at=session_expiry_utc(settings.SESSION_TTL_MINUTES),
    )
    db.add(session_row)

    if not user.preference:
        db.add(UserPreference(user_id=user.id, language="en", default_post_id=user.primary_post_id))
        db.flush()
        db.refresh(user)

    record_audit_log(
        db,
        action="auth.login_success",
        entity_type="user",
        entity_id=user.id,
        user_id=user.id,
        post_id=user.primary_post_id,
        metadata={"username": user.username},
        ip_address=ip,
    )
    db.commit()
    login_rate_limiter.clear(rate_key)

    max_age = settings.SESSION_TTL_MINUTES * 60
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/",
    )

    return _build_auth_user_out(CurrentUserContext(user=user, session=session_row))


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    ctx: CurrentUserContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke active session and clear authentication cookies."""
    settings = get_settings()
    ctx.session.revoked_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        action="auth.logout",
        entity_type="user",
        entity_id=ctx.id,
        user_id=ctx.id,
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    response.delete_cookie(settings.SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(settings.CSRF_COOKIE_NAME, path="/")
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=AuthUserOut)
def get_me(ctx: CurrentUserContext = Depends(get_current_user_context)) -> AuthUserOut:
    """Return current authenticated user profile, roles, permissions, and preferences."""
    return _build_auth_user_out(ctx)


@router.put("/preferences", response_model=UserPreferenceOut)
def update_my_preferences(
    payload: UserPreferenceUpdate,
    ctx: CurrentUserContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> UserPreferenceOut:
    """Persist per-user language, default post, and sidebar preferences."""
    pref = ctx.user.preference
    if not pref:
        pref = UserPreference(user_id=ctx.id, language="en")
        db.add(pref)

    if payload.language is not None:
        pref.language = payload.language
    if payload.default_post_id is not None:
        if not ctx.can_access_post(payload.default_post_id):
            raise HTTPException(status_code=403, detail="Unauthorized default post")
        pref.default_post_id = payload.default_post_id
    if payload.sidebar_collapsed is not None:
        pref.sidebar_collapsed = payload.sidebar_collapsed
    if payload.date_format is not None:
        pref.date_format = payload.date_format

    db.commit()
    db.refresh(pref)
    return UserPreferenceOut.model_validate(pref)
