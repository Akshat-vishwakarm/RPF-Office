"""Authentication, RBAC, CSRF, inactive account, and cross-post IDOR tests."""

from fastapi.testclient import TestClient

from tests.conftest import login_as


def test_health_endpoint(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_unauthenticated_blocked(client: TestClient):
    res = client.get("/api/v1/staff")
    assert res.status_code == 401


def test_invalid_login_rejected(client: TestClient):
    res = client.post(
        "/api/v1/auth/login",
        json={"username": "officer_demo", "password": "WrongPassword123"},
    )
    assert res.status_code == 401


def test_csrf_required_for_mutations(client: TestClient):
    me = login_as(client, "admin_demo")
    assert "admin" in me["roles"]

    # Remove X-CSRF-Token header while keeping cookies
    saved_csrf = client.headers.pop("X-CSRF-Token")
    res = client.put("/api/v1/auth/preferences", json={"language": "hi"})
    assert res.status_code == 403
    assert "CSRF" in res.json()["detail"]

    client.headers["X-CSRF-Token"] = saved_csrf
    ok = client.put("/api/v1/auth/preferences", json={"language": "hi"})
    assert ok.status_code == 200
    assert ok.json()["language"] == "hi"
    client.put("/api/v1/auth/preferences", json={"language": "en"})


def test_inactive_user_cannot_login(client: TestClient):
    login_as(client, "admin_demo")
    users = client.get("/api/v1/users?search=viewer_demo").json()["items"]
    viewer_id = users[0]["id"]

    # Deactivate viewer_demo
    deact = client.put(f"/api/v1/users/{viewer_id}", json={"is_active": False})
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    client.post("/api/v1/auth/logout")
    client.headers.pop("X-CSRF-Token", None)

    fail = client.post(
        "/api/v1/auth/login",
        json={"username": "viewer_demo", "password": "RpfDemo@2026!"},
    )
    assert fail.status_code == 403

    # Reactivate viewer_demo
    login_as(client, "admin_demo")
    react = client.put(f"/api/v1/users/{viewer_id}", json={"is_active": True})
    assert react.status_code == 200


def test_role_restrictions_and_contact_redaction(client: TestClient):
    # Duty Officer cannot view restricted staff contact info or manage users or approve rosters
    login_as(client, "officer_demo")
    staff_res = client.get("/api/v1/staff")
    assert staff_res.status_code == 200
    assert staff_res.json()["items"][0]["phone"] is None

    assert client.get("/api/v1/users").status_code == 403
    assert client.get("/api/v1/audit-logs").status_code == 403

    # Viewer cannot mutate or export or view draft rosters
    client.post("/api/v1/auth/logout")
    client.headers.pop("X-CSRF-Token", None)
    login_as(client, "viewer_demo")
    rosters = client.get("/api/v1/rosters").json()["items"]
    assert all(r["status"] in {"published", "archived"} for r in rosters)
    assert client.get("/api/v1/reports/export/pdf?report_type=strength").status_code == 403
    assert client.post("/api/v1/rosters", json={"post_id": rosters[0]["post_id"], "roster_date": "2026-12-30"}).status_code == 403


def test_cross_post_idor_blocked(client: TestClient):
    # Admin gets VGI post_id
    login_as(client, "admin_demo")
    posts = {p["code"]: p for p in client.get("/api/v1/posts").json()}
    vgi_id = posts["VGI"]["id"]

    # officer_demo is authorized only for BUD, must get 403 on VGI resources
    client.post("/api/v1/auth/logout")
    client.headers.pop("X-CSRF-Token", None)
    login_as(client, "officer_demo")

    assert client.get(f"/api/v1/staff?post_id={vgi_id}").status_code == 403
    assert client.get(f"/api/v1/duty-locations?post_id={vgi_id}").status_code == 403
    assert client.post("/api/v1/rosters", json={"post_id": vgi_id, "roster_date": "2026-12-28"}).status_code == 403
