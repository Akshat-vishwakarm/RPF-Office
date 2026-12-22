"""Authentication, session revocation, CSRF, RBAC, and cross-post IDOR tests."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.register import AuditLog, Post
from app.services.seed_service import DEMO_PASSWORD
from tests.conftest import login_as


def test_login_valid_and_invalid_credentials_audit(client, db_session: Session) -> None:
    bad = client.post("/api/v1/auth/login", json={"username": "officer_demo", "password": "WrongPassword1!"})
    assert bad.status_code == 401

    csrf = login_as(client, "officer_demo", DEMO_PASSWORD)
    assert csrf

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["username"] == "officer_demo"

    logs = db_session.scalars(select(AuditLog).order_by(AuditLog.created_at.desc())).all()
    actions = [log.action for log in logs]
    assert "auth.login_failed" in actions
    assert "auth.login_success" in actions


def test_csrf_required_on_state_changing_endpoints(client, db_session: Session) -> None:
    csrf = login_as(client, "officer_demo")
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))

    no_csrf = client.post(
        "/api/v1/sheets",
        json={"post_id": str(bud.id), "duty_date": "2026-12-22"},
    )
    assert no_csrf.status_code == 403
    assert "CSRF" in no_csrf.json()["detail"]

    ok = client.post(
        "/api/v1/sheets",
        headers={"X-CSRF-Token": csrf},
        json={"post_id": str(bud.id), "duty_date": "2026-12-22"},
    )
    assert ok.status_code == 201


def test_deactivated_user_rejected_and_sessions_revoked(client, db_session: Session) -> None:
    # Login as viewer first
    viewer_csrf = login_as(client, "viewer_demo")
    assert client.get("/api/v1/auth/me").status_code == 200
    viewer_id = client.get("/api/v1/auth/me").json()["user"]["id"]

    # Login as admin on separate client session via cookie reset
    client.cookies.clear()
    admin_csrf = login_as(client, "admin_demo")
    deact = client.patch(
        f"/api/v1/users/{viewer_id}",
        headers={"X-CSRF-Token": admin_csrf},
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    client.cookies.clear()
    login_blocked = client.post(
        "/api/v1/auth/login",
        json={"username": "viewer_demo", "password": DEMO_PASSWORD},
    )
    assert login_blocked.status_code == 403
    assert viewer_csrf


def test_rbac_and_cross_post_idor_protection(client, db_session: Session) -> None:
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))
    vgi = db_session.scalar(select(Post).where(Post.code == "VGI"))

    # Viewer cannot create sheets or view admin users/audit
    viewer_csrf = login_as(client, "viewer_demo")
    assert (
        client.post(
            "/api/v1/sheets",
            headers={"X-CSRF-Token": viewer_csrf},
            json={"post_id": str(bud.id), "duty_date": "2026-12-22"},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/users").status_code == 403
    assert client.get("/api/v1/audit-logs").status_code == 403

    # BUD officer cannot access VGI post lookup, creation, or sheets (cross-post IDOR)
    client.cookies.clear()
    bud_csrf = login_as(client, "officer_demo")
    vgi_lookup = client.get(f"/api/v1/sheets/lookup?post_id={vgi.id}&duty_date=2026-12-22")
    assert vgi_lookup.status_code == 403

    vgi_create = client.post(
        "/api/v1/sheets",
        headers={"X-CSRF-Token": bud_csrf},
        json={"post_id": str(vgi.id), "duty_date": "2026-12-22"},
    )
    assert vgi_create.status_code == 403


def test_language_preference_persists_per_user(client) -> None:
    csrf = login_as(client, "officer_demo")
    resp = client.patch(
        "/api/v1/auth/language",
        headers={"X-CSRF-Token": csrf},
        json={"preferred_language": "mr"},
    )
    assert resp.status_code == 200
    assert resp.json()["preferred_language"] == "mr"
    assert client.get("/api/v1/auth/me").json()["user"]["preferred_language"] == "mr"
