"""Tests for 10 historical demo charts, partial name search, disambiguation, and 7-day duty history."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.register import DailySheet, Post, StaffMember
from tests.conftest import login_as


def test_ten_demo_historical_charts_seeded_with_demo_marker(client, db_session: Session) -> None:
    login_as(client, "officer_demo")
    resp = client.get("/api/v1/sheets?limit=50")
    assert resp.status_code == 200
    sheets = resp.json()
    demo_sheets = [s for s in sheets if s["is_demo_data"] is True]
    assert len(demo_sheets) == 10
    dates = sorted(s["duty_date"] for s in demo_sheets)
    assert dates[0] == "2026-12-12"
    assert dates[-1] == "2026-12-21"


def test_partial_name_search_and_cross_post_protection(client, db_session: Session) -> None:
    login_as(client, "officer_demo")
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))
    vgi = db_session.scalar(select(Post).where(Post.code == "VGI"))

    pan_res = client.get(f"/api/v1/staff/search?q=Pan&post_id={bud.id}")
    assert pan_res.status_code == 200
    names = [item["full_name"] for item in pan_res.json()]
    assert "Pankaj Ram" in names
    assert "Pankaj Kumar" in names

    subh_res = client.get(f"/api/v1/staff/search?q=Subh&post_id={bud.id}")
    assert subh_res.status_code == 200
    assert [item["full_name"] for item in subh_res.json()] == ["Subh"]

    # Rank prefix stripped seamlessly
    pref_res = client.get(f"/api/v1/staff/search?q=CT+Pankaj&post_id={bud.id}")
    assert pref_res.status_code == 200
    assert len(pref_res.json()) == 2

    # Cross-post IDOR guard
    vgi_res = client.get(f"/api/v1/staff/search?q=Pankaj&post_id={vgi.id}")
    assert vgi_res.status_code == 403


def test_seven_day_window_date_logic_and_midnight_shift_for_pankaj_ram(
    client, db_session: Session
) -> None:
    login_as(client, "officer_demo")
    pankaj_ram = db_session.scalar(select(StaffMember).where(StaffMember.full_name == "Pankaj Ram"))
    assert pankaj_ram is not None

    # Reference date 22 Dec 2026 -> window 15 Dec 2026 through 21 Dec 2026 (no future dates)
    hist_22 = client.get(
        f"/api/v1/staff/{pankaj_ram.id}/duty-history?reference_date=2026-12-22&days=7"
    )
    assert hist_22.status_code == 200
    data = hist_22.json()
    assert data["has_history"] is True
    assert data["window_start"] == "2026-12-15"
    assert data["window_end"] == "2026-12-21"
    assert data["summary"]["total_duty_days"] == 6
    assert data["summary"]["night_shifts"] == 2
    assert data["summary"]["morning_shifts"] == 2
    assert data["summary"]["evening_shifts"] == 2
    assert data["summary"]["rest_days"] == 1
    assert data["summary"]["leave_days"] == 0
    assert all(rec["duty_date"] <= "2026-12-21" for rec in data["records"])
    assert any(rec["crosses_midnight"] is True and rec["shift_category"] == "night" for rec in data["records"])

    # Shifting reference_date to 19 Dec 2026 shifts window to 12..18 Dec 2026 (includes 13 Dec leave!)
    hist_19 = client.get(
        f"/api/v1/staff/{pankaj_ram.id}/duty-history?reference_date=2026-12-19&days=7"
    )
    assert hist_19.status_code == 200
    data_19 = hist_19.json()
    assert data_19["window_start"] == "2026-12-12"
    assert data_19["window_end"] == "2026-12-18"
    assert data_19["summary"]["leave_days"] == 1
    assert data_19["summary"]["rest_days"] == 1
    assert all(rec["duty_date"] < "2026-12-19" for rec in data_19["records"])


def test_similar_names_not_merged_and_employee_without_history(
    client, db_session: Session
) -> None:
    login_as(client, "officer_demo")
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))

    pankaj_ram = db_session.scalar(select(StaffMember).where(StaffMember.full_name == "Pankaj Ram"))
    pankaj_kumar = db_session.scalar(select(StaffMember).where(StaffMember.full_name == "Pankaj Kumar"))
    subh = db_session.scalar(select(StaffMember).where(StaffMember.full_name == "Subh"))
    vikas = db_session.scalar(select(StaffMember).where(StaffMember.full_name == "Vikas Nair"))

    # Add a distinct second employee who shares exact name "Pankaj Ram" with rank HC
    duplicate_name_emp = StaffMember(
        post_id=bud.id,
        employee_code="DEMO-BUD-999",
        full_name="Pankaj Ram",
        normalized_name="pankaj ram",
        rank="HC",
        is_active=True,
        is_demo_data=True,
    )
    db_session.add(duplicate_name_emp)
    db_session.commit()

    # Search returns both without merging
    search_resp = client.get(f"/api/v1/staff/search?q=Pankaj Ram&post_id={bud.id}")
    assert len(search_resp.json()) == 2

    # CT Pankaj Ram retains CT records while HC Pankaj Ram does NOT absorb CT Pankaj Ram's shifts
    ct_hist = client.get(f"/api/v1/staff/{pankaj_ram.id}/duty-history?reference_date=2026-12-22&days=7").json()
    hc_hist = client.get(f"/api/v1/staff/{duplicate_name_emp.id}/duty-history?reference_date=2026-12-22&days=7").json()
    assert ct_hist["summary"]["total_duty_days"] == 6
    assert hc_hist["has_history"] is False

    # Pankaj Kumar has leave + outstation distinct from Pankaj Ram
    pk_hist = client.get(f"/api/v1/staff/{pankaj_kumar.id}/duty-history?reference_date=2026-12-22&days=7").json()
    assert pk_hist["summary"]["leave_days"] == 2
    assert pk_hist["summary"]["outstation_days"] == 1

    # Subh has sick + leave + rest + duty
    subh_hist = client.get(f"/api/v1/staff/{subh.id}/duty-history?reference_date=2026-12-22&days=7").json()
    assert subh_hist["summary"]["sick_days"] == 1
    assert subh_hist["summary"]["rest_days"] == 1
    assert subh_hist["summary"]["leave_days"] == 1

    # Vikas Nair has 0 records
    empty_hist = client.get(f"/api/v1/staff/{vikas.id}/duty-history?reference_date=2026-12-22&days=7").json()
    assert empty_hist["has_history"] is False
    assert empty_hist["records"] == []

    # Manual unknown name does not crash and does not create any StaffMember duplicate
    before_count = len(db_session.scalars(select(StaffMember)).all())
    manual_hist = client.get(
        f"/api/v1/staff/duty-history/by-name?name=Manual+Unknown+Employee&reference_date=2026-12-22&post_id={bud.id}"
    )
    assert manual_hist.status_code == 200
    assert manual_hist.json()["has_history"] is False
    after_count = len(db_session.scalars(select(StaffMember)).all())
    assert before_count == after_count
