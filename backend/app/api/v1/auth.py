"""Authentication, session management, rate limiting, and user language endpoints."""

from collections import defaultdict, deque
from datetime import datetime, timezone
import time
from typing import Deque, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_client_ip, get_current_session, get_current_user, serialize_user_out
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_session_token,
    session_expiry_utc,
    verify_password,
)
from app.models.auth import Role, User, UserSession
from app.models.mixins import utc_now
from app.schemas.auth import LanguagePreferenceRequest, LoginRequest, LoginResponse, UserOut
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Lightweight in-memory failed login window limiter (rate-limiting brute force attempts)
_FAILED_LOGINS: Dict[str, Deque[float]] = defaultdict(deque)
MAX_FAILED_ATTEMPTS = 12
WINDOW_SECONDS = 300


def _check_rate_limit(key: str) -> None:
    now = time.monotonic()
    q = _FAILED_LOGINS[key]
    while q and now - q[0] > WINDOW_SECONDS:
        q.popleft()
    if len(q) >= MAX_FAILED_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait a few minutes before retrying.",
        )


def _record_failed_attempt(key: str) -> None:
    _FAILED_LOGINS[key].append(time.monotonic())


def _clear_failed_attempts(key: str) -> None:
    _FAILED_LOGINS.pop(key, None)


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    settings = get_settings()
    ip_addr = get_client_ip(request)
    rate_key = f"{ip_addr}:{payload.username.lower()}"
    _check_rate_limit(rate_key)

    user = db.scalar(
        select(User)
        .options(
            selectinload(User.roles).selectinload(Role.permissions),
            selectinload(User.assigned_posts),
        )
        .where(User.username == payload.username.strip())
    )

    if not user or not verify_password(payload.password, user.password_hash):
        _record_failed_attempt(rate_key)
        record_audit_log(
            db,
            user_id=user.id if user else None,
            action="auth.login_failed",
            details={"username": payload.username.strip(), "reason": "invalid_credentials"},
            ip_address=ip_addr,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if not user.is_active:
        record_audit_log(
            db,
            user_id=user.id,
            action="auth.login_failed",
            details={"username": user.username, "reason": "inactive_account"},
            ip_address=ip_addr,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account is deactivated. Contact an administrator.",
        )

    _clear_failed_attempts(rate_key)
    raw_token = generate_session_token()
    csrf_token = generate_csrf_token()
    token_hash = hash_session_token(raw_token, settings.SECRET_KEY)
    expires_at = session_expiry_utc(settings.SESSION_TTL_MINUTES)

    session = UserSession(
        user_id=user.id,
        token_hash=token_hash,
        csrf_token=csrf_token,
        ip_address=ip_addr,
        user_agent=(request.headers.get("User-Agent") or "")[:255],
        expires_at=expires_at,
    )
    user.last_login_at = utc_now()
    db.add(session)
    record_audit_log(
        db,
        user_id=user.id,
        action="auth.login_success",
        details={"username": user.username},
        ip_address=ip_addr,
    )
    db.commit()
    db.refresh(user)

    max_age = settings.SESSION_TTL_MINUTES * 60
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=raw_token,
        max_age=max_age,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )

    return LoginResponse(user=serialize_user_out(user), csrf_token=csrf_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    session_tuple: tuple[UserSession, User] = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> Response:
    settings = get_settings()
    session, user = session_tuple
    session.revoked_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        user_id=user.id,
        action="auth.logout",
        details={"username": user.username},
        ip_address=get_client_ip(request),
    )
    db.commit()

    response.delete_cookie(key=settings.SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=settings.CSRF_COOKIE_NAME, path="/")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/session")
def get_session_state(
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """Non-error bootstrap endpoint returning active session status without 401 console noise."""
    settings = get_settings()
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not raw_token:
        return {"authenticated": False, "user": None, "csrf_token": None}

    token_hash = hash_session_token(raw_token, settings.SECRET_KEY)
    session = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
    if not session or session.revoked_at is not None or session.expires_at <= utc_now():
        return {"authenticated": False, "user": None, "csrf_token": None}

    user = db.scalar(
        select(User)
        .options(
            selectinload(User.roles).selectinload(Role.permissions),
            selectinload(User.assigned_posts),
        )
        .where(User.id == session.user_id)
    )
    if not user or not user.is_active:
        return {"authenticated": False, "user": None, "csrf_token": None}

    return {
        "authenticated": True,
        "user": serialize_user_out(user),
        "csrf_token": session.csrf_token,
    }


@router.get("/me", response_model=LoginResponse)
def me(
    session_tuple: tuple[UserSession, User] = Depends(get_current_session),
) -> LoginResponse:
    session, user = session_tuple
    return LoginResponse(user=serialize_user_out(user), csrf_token=session.csrf_token)


@router.patch("/language", response_model=UserOut)
def update_language_preference(
    payload: LanguagePreferenceRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    user.preferred_language = payload.preferred_language
    record_audit_log(
        db,
        user_id=user.id,
        action="user.language_updated",
        details={"preferred_language": payload.preferred_language},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return serialize_user_out(user)
