"""Manual roster editor, 9 conflict checks, concurrency locking, and approval workflow tests."""

from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.conftest import login_as


def test_roster_lifecycle_conflicts_and_concurrency(client: TestClient):
    login_as(client, "officer_demo")
    posts = {p["code"]: p for p in client.get("/api/v1/posts").json()}
    bud_id = posts["BUD"]["id"]
    locs = client.get(f"/api/v1/duty-locations?post_id={bud_id}").json()
    shifts = {s["code"]: s for s in client.get(f"/api/v1/shifts?post_id={bud_id}").json()}
    staff_list = client.get(f"/api/v1/staff?post_id={bud_id}&status=active&page_size=50").json()["items"]

    target_date = str(date.today() + timedelta(days=5))
    r_res = client.post("/api/v1/rosters", json={"post_id": bud_id, "roster_date": target_date, "notes": "Test Roster"})
    assert r_res.status_code == 201, r_res.text
    roster = r_res.json()
    roster_id = roster["id"]

    # Manual assignment (incomplete draft allowed: only 1 assignment!)
    s1 = staff_list[0]
    s2 = staff_list[1]
    a1 = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": roster_id,
            "duty_location_id": locs[0]["id"],
            "shift_id": shifts["MORNING"]["id"],
            "staff_id": s1["id"],
            "expected_roster_version": roster["version"],
        },
    )
    assert a1.status_code == 201, a1.text
    a1_id = a1.json()["id"]

    # Concurrency conflict test: stale expected_roster_version=1 must fail with 409!
    stale_res = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": roster_id,
            "duty_location_id": locs[1]["id"],
            "shift_id": shifts["MORNING"]["id"],
            "staff_id": s2["id"],
            "expected_roster_version": 1,
        },
    )
    assert stale_res.status_code == 409
    assert "modified by another user" in stale_res.json()["detail"]

    # Duplicate / overlapping shift conflict for s1 on same shift
    dup_res = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": roster_id,
            "duty_location_id": locs[1]["id"],
            "shift_id": shifts["MORNING"]["id"],
            "staff_id": s1["id"],
            "expected_roster_version": 2,
        },
    )
    assert dup_res.status_code == 409
    assert any(c["code"] == "OVERLAPPING_SHIFT" for c in dup_res.json()["detail"]["conflicts"])

    # Rest-period conflict: Night shift (19:00-07:00) on target_date has 0h rest after Morning (07:00-15:00) = 4h rest < 8h!
    rest_res = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": roster_id,
            "duty_location_id": locs[1]["id"],
            "shift_id": shifts["NIGHT"]["id"],
            "staff_id": s1["id"],
            "expected_roster_version": 2,
        },
    )
    assert rest_res.status_code == 409
    assert any(c["code"] == "INSUFFICIENT_REST_PERIOD" for c in rest_res.json()["detail"]["conflicts"])

    # Leave conflict: approve CL for s2 on target_date, then try assigning s2 -> 409
    client.post("/api/v1/auth/logout")
    client.headers.pop("X-CSRF-Token", None)
    login_as(client, "ipf_demo")

    lv = client.post(
        "/api/v1/leave",
        json={
            "post_id": bud_id,
            "staff_id": s2["id"],
            "category": "CL",
            "start_date": target_date,
            "end_date": target_date,
            "reason": "Test leave",
            "auto_approve": True,
        },
    )
    assert lv.status_code == 201
    leave_conflict = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": roster_id,
            "duty_location_id": locs[1]["id"],
            "shift_id": shifts["MORNING"]["id"],
            "staff_id": s2["id"],
            "expected_roster_version": 2,
        },
    )
    assert leave_conflict.status_code == 409
    assert any(c["code"] == "STAFF_ON_APPROVED_LEAVE" for c in leave_conflict.json()["detail"]["conflicts"])

    # Outstation conflict for staff_list[2]
    s3 = staff_list[2]
    ext = client.post(
        "/api/v1/external-deployments",
        json={
            "post_id": bud_id,
            "staff_id": s3["id"],
            "assignment_type": "training",
            "destination": "Training Academy",
            "start_date": target_date,
            "end_date": target_date,
            "status": "active",
        },
    )
    assert ext.status_code == 201
    out_conflict = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": roster_id,
            "duty_location_id": locs[1]["id"],
            "shift_id": shifts["MORNING"]["id"],
            "staff_id": s3["id"],
            "expected_roster_version": 2,
        },
    )
    assert out_conflict.status_code == 409
    assert any(c["code"] == "STAFF_ON_OUTSTATION_DUTY" for c in out_conflict.json()["detail"]["conflicts"])

    # Update assignment s1 -> Evening shift succeeds (version 2 -> 3)
    upd = client.put(
        f"/api/v1/assignments/{a1_id}",
        json={"shift_id": shifts["EVENING"]["id"], "notes": "Moved to evening", "expected_roster_version": 2},
    )
    assert upd.status_code == 200
    assert upd.json()["shift_code"] == "EVENING"

    # Approval workflow: officer submits -> ipf approves -> ipf publishes -> ipf revises (creating revision snapshot)
    client.post("/api/v1/auth/logout")
    client.headers.pop("X-CSRF-Token", None)
    login_as(client, "officer_demo")

    sub = client.post(f"/api/v1/rosters/{roster_id}/submit", json={"expected_version": 3, "remarks": "Ready"})
    assert sub.status_code == 200
    assert sub.json()["status"] == "submitted"

    # Officer cannot approve own roster!
    assert client.post(f"/api/v1/rosters/{roster_id}/approve", json={"expected_version": 4}).status_code == 403

    client.post("/api/v1/auth/logout")
    client.headers.pop("X-CSRF-Token", None)
    login_as(client, "ipf_demo")

    app_res = client.post(f"/api/v1/rosters/{roster_id}/approve", json={"expected_version": 4, "remarks": "Approved"})
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"

    pub_res = client.post(f"/api/v1/rosters/{roster_id}/publish", json={"expected_version": 5, "remarks": "Published"})
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"

    # Direct edit of published roster blocked
    blocked_edit = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": roster_id,
            "duty_location_id": locs[1]["id"],
            "shift_id": shifts["MORNING"]["id"],
            "staff_id": staff_list[3]["id"],
            "expected_roster_version": 6,
        },
    )
    assert blocked_edit.status_code == 409

    # Formal revision preserves snapshot
    rev_res = client.post(
        f"/api/v1/rosters/{roster_id}/revise",
        json={"expected_version": 6, "reason": "Emergency replacement needed for evening beat"},
    )
    assert rev_res.status_code == 200
    rev_data = rev_res.json()
    assert rev_data["status"] == "draft"
    assert rev_data["current_revision_no"] == 1
    assert len(rev_data["revisions"]) == 1
    assert rev_data["revisions"][0]["reason"] == "Emergency replacement needed for evening beat"

    # Check audit log recorded workflow events
    audits = client.get(f"/api/v1/audit-logs?post_id={bud_id}").json()["items"]
    actions = {a["action"] for a in audits}
    assert {"roster.submitted", "roster.approved", "roster.published", "roster.revised"}.issubset(actions)


def test_midnight_crossing_shift_overlap_and_sick_conflict(client: TestClient):
    """Verify Day D Night (19:00-07:00) overlaps with Day D+1 Early shift (05:00-13:00), and SICK blocks duty."""
    login_as(client, "ipf_demo")
    posts = {p["code"]: p for p in client.get("/api/v1/posts").json()}
    bud_id = posts["BUD"]["id"]
    locs = client.get(f"/api/v1/duty-locations?post_id={bud_id}").json()
    shifts = {s["code"]: s for s in client.get(f"/api/v1/shifts?post_id={bud_id}").json()}
    staff_list = client.get(f"/api/v1/staff?post_id={bud_id}&status=active&page_size=50").json()["items"]

    early_sh = client.post(
        "/api/v1/shifts",
        json={
            "post_id": bud_id,
            "code": "EARLY_TEST",
            "name": "Early Track Watch",
            "start_time": "05:00:00",
            "end_time": "13:00:00",
            "min_rest_hours": 8,
        },
    ).json()

    day_d = date.today() + timedelta(days=20)
    day_d1 = day_d + timedelta(days=1)

    r_d = client.post("/api/v1/rosters", json={"post_id": bud_id, "roster_date": str(day_d)}).json()
    r_d1 = client.post("/api/v1/rosters", json={"post_id": bud_id, "roster_date": str(day_d1)}).json()

    s_night = staff_list[4]
    a_night = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": r_d["id"],
            "duty_location_id": locs[0]["id"],
            "shift_id": shifts["NIGHT"]["id"],
            "staff_id": s_night["id"],
            "expected_roster_version": r_d["version"],
        },
    )
    assert a_night.status_code == 201

    # Assign same staff on Day D+1 Early (05:00-13:00) -> intersects [Day D 19:00, Day D+1 07:00)
    overlap = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": r_d1["id"],
            "duty_location_id": locs[0]["id"],
            "shift_id": early_sh["id"],
            "staff_id": s_night["id"],
            "expected_roster_version": r_d1["version"],
        },
    )
    assert overlap.status_code == 409
    assert any(c["code"] == "OVERLAPPING_SHIFT" for c in overlap.json()["detail"]["conflicts"])

    # Verify SICK status blocks assignment
    s_sick = staff_list[5]
    lv = client.post(
        "/api/v1/leave",
        json={
            "post_id": bud_id,
            "staff_id": s_sick["id"],
            "category": "SICK",
            "start_date": str(day_d1),
            "end_date": str(day_d1),
            "reason": "Medical check",
            "auto_approve": True,
        },
    )
    assert lv.status_code == 201
    sick_block = client.post(
        "/api/v1/assignments",
        json={
            "roster_id": r_d1["id"],
            "duty_location_id": locs[1]["id"],
            "shift_id": shifts["MORNING"]["id"],
            "staff_id": s_sick["id"],
            "expected_roster_version": r_d1["version"],
        },
    )
    assert sick_block.status_code == 409
    assert any(c["code"] == "STAFF_SICK_OR_OVERSTAY" for c in sick_block.json()["detail"]["conflicts"])

