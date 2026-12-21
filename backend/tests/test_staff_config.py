"""Staff management, configurable locations, and midnight-crossing shift tests."""

from fastapi.testclient import TestClient

from tests.conftest import login_as


def test_staff_crud_and_soft_deactivation(client: TestClient):
    login_as(client, "ipf_demo")
    posts = {p["code"]: p for p in client.get("/api/v1/posts").json()}
    ranks = {r["code"]: r for r in client.get("/api/v1/staff/ranks").json()}
    bud_id = posts["BUD"]["id"]

    create_res = client.post(
        "/api/v1/staff",
        json={
            "employee_code": "TEST-BUD-991",
            "full_name": "Test Constable Demo",
            "rank_id": ranks["CT"]["id"],
            "post_id": bud_id,
            "phone": "9998887776",
        },
    )
    assert create_res.status_code == 201, create_res.text
    emp = create_res.json()
    assert emp["phone"] == "9998887776"  # IPF has staff:view_contact

    # Search
    search_res = client.get("/api/v1/staff?search=TEST-BUD-991").json()
    assert search_res["total"] == 1

    # Update
    upd_res = client.put(
        f"/api/v1/staff/{emp['id']}",
        json={"full_name": "Test Constable Updated"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["full_name"] == "Test Constable Updated"

    # Soft deactivation preserves record
    deact_res = client.post(f"/api/v1/staff/{emp['id']}/deactivate")
    assert deact_res.status_code == 200
    assert deact_res.json()["status"] == "inactive"
    assert deact_res.json()["deactivated_at"] is not None

    detail_res = client.get(f"/api/v1/staff/{emp['id']}")
    assert detail_res.status_code == 200


def test_configurable_location_and_midnight_shift(client: TestClient):
    login_as(client, "admin_demo")
    posts = {p["code"]: p for p in client.get("/api/v1/posts").json()}
    bud_id = posts["BUD"]["id"]

    loc_res = client.post(
        "/api/v1/duty-locations",
        json={"post_id": bud_id, "code": "BUD-TEST", "name": "Demo Foot Overbridge South", "default_required_staff": 1},
    )
    assert loc_res.status_code == 201
    loc_id = loc_res.json()["id"]

    # Deactivate location
    loc_upd = client.put(f"/api/v1/duty-locations/{loc_id}", json={"is_active": False})
    assert loc_upd.status_code == 200
    assert loc_upd.json()["is_active"] is False

    # Midnight-crossing shift (21:00 to 05:00 = 480 min)
    sh_res = client.post(
        "/api/v1/shifts",
        json={
            "post_id": bud_id,
            "code": "SPECIAL_NIGHT",
            "name": "Special Night Watch",
            "start_time": "21:00:00",
            "end_time": "05:00:00",
            "min_rest_hours": 8,
        },
    )
    assert sh_res.status_code == 201
    sh = sh_res.json()
    assert sh["crosses_midnight"] is True
    assert sh["duration_minutes"] == 480
    client.put(f"/api/v1/shifts/{sh['id']}", json={"is_active": False})
