"""Tests for digital register creation, uniqueness, cell persistence, and strength reconciliation."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.register import Post
from tests.conftest import login_as


def _build_save_payload(sheet: dict) -> dict:
    return {
        "version": sheet["version"],
        "header_title": sheet["header_title"],
        "office_designation": sheet["office_designation"],
        "night_shift_label": sheet["night_shift_label"],
        "night_shift_date_label": sheet["night_shift_date_label"],
        "morning_shift_label": sheet["morning_shift_label"],
        "evening_shift_label": sheet["evening_shift_label"],
        "duty_entries": sheet["duty_entries"],
        "rest_entries": sheet["rest_entries"],
        "leave_entries": sheet["leave_entries"],
        "sick_entries": sheet["sick_entries"],
        "strength_entries": sheet["strength_entries"],
    }


def test_sheet_creation_template_structure_and_duplicate_check(client, db_session: Session) -> None:
    csrf = login_as(client, "officer_demo")
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))

    lookup = client.get(f"/api/v1/sheets/lookup?post_id={bud.id}&duty_date=2026-12-22")
    assert lookup.status_code == 200
    assert lookup.json()["exists"] is False
    assert lookup.json()["day_name"] == "TUESDAY"

    created = client.post(
        "/api/v1/sheets",
        headers={"X-CSRF-Token": csrf},
        json={"post_id": str(bud.id), "duty_date": "2026-12-22"},
    )
    assert created.status_code == 201
    sheet = created.json()

    main_rows = [d for d in sheet["duty_entries"] if d["section"] == "main"]
    add_rows = [d for d in sheet["duty_entries"] if d["section"] == "additional"]
    assert len(main_rows) == 12
    assert len(add_rows) == 10
    assert len(sheet["rest_entries"]) == 9
    assert len(sheet["leave_entries"]) == 9
    assert len(sheet["sick_entries"]) == 4
    assert len(sheet["strength_entries"]) == 7

    # Duplicate check via POST and lookup
    dup = client.post(
        "/api/v1/sheets",
        headers={"X-CSRF-Token": csrf},
        json={"post_id": str(bud.id), "duty_date": "2026-12-22"},
    )
    assert dup.status_code == 409
    assert dup.json()["detail"]["existing_sheet_id"] == sheet["id"]

    lookup_after = client.get(f"/api/v1/sheets/lookup?post_id={bud.id}&duty_date=2026-12-22")
    assert lookup_after.json()["exists"] is True
    assert lookup_after.json()["sheet_id"] == sheet["id"]


def test_draft_persistence_unicode_multiline_and_optimistic_lock(client, db_session: Session) -> None:
    csrf = login_as(client, "officer_demo")
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))

    sheet = client.post(
        "/api/v1/sheets",
        headers={"X-CSRF-Token": csrf},
        json={"post_id": str(bud.id), "duty_date": "2026-12-23"},
    ).json()

    payload = _build_save_payload(sheet)
    # Enter multiline English + Hindi + Marathi text into cell & outstation items
    payload["duty_entries"][0]["shift_1_text"] = "ASI R. K. Verma\nनियंत्रण कक्ष प्रभारी"
    payload["duty_entries"][0]["shift_2_text"] = "HC P. T. Pawar (सकाळ पाळी)"
    payload["duty_entries"][-1]["outstation_items"].append({"serial": "06", "text": "CT Demo Six - Special Aid"})
    payload["rest_entries"][0]["employee_name"] = "CT S. B. Kulkarni"
    payload["rest_entries"][0]["type_period"] = "CR-01"
    payload["rest_entries"][0]["from_to"] = "23/12/2026"

    saved = client.put(
        f"/api/v1/sheets/{sheet['id']}/draft",
        headers={"X-CSRF-Token": csrf},
        json=payload,
    )
    assert saved.status_code == 200
    updated = saved.json()
    assert updated["version"] == 2
    assert updated["duty_entries"][0]["shift_1_text"] == "ASI R. K. Verma\nनियंत्रण कक्ष प्रभारी"
    assert updated["duty_entries"][0]["shift_2_text"] == "HC P. T. Pawar (सकाळ पाळी)"
    assert len(updated["duty_entries"][-1]["outstation_items"]) == 6
    assert updated["rest_entries"][0]["employee_name"] == "CT S. B. Kulkarni"

    # Stale version causes 409 Conflict instead of silent overwrite
    stale = client.put(
        f"/api/v1/sheets/{sheet['id']}/draft",
        headers={"X-CSRF-Token": csrf},
        json=payload,  # still version=1
    )
    assert stale.status_code == 409


def test_strength_reconciliation_never_silently_overwrites_and_calc_works(client, db_session: Session) -> None:
    csrf = login_as(client, "officer_demo")
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))

    sheet = client.post(
        "/api/v1/sheets",
        headers={"X-CSRF-Token": csrf},
        json={"post_id": str(bud.id), "duty_date": "2026-12-24"},
    ).json()

    payload = _build_save_payload(sheet)
    # Deliberately set Present=43, Leave=7, Sick=1, but Total Present=99 (mismatch) and wrong row total
    for row in payload["strength_entries"]:
        if row["particular_key"] == "present":
            row.update({"ipf": 1, "si": 1, "asi": 4, "hc": 11, "ct": 26, "total": 43})
        elif row["particular_key"] == "leave":
            row.update({"ipf": 0, "si": 0, "asi": 1, "hc": 1, "ct": 5, "total": 7})
        elif row["particular_key"] == "sick":
            row.update({"ipf": 0, "si": 0, "asi": 0, "hc": 0, "ct": 1, "total": 1})
        elif row["particular_key"] == "total_present":
            row.update({"ipf": 1, "si": 1, "asi": 3, "hc": 10, "ct": 20, "total": 99})

    saved = client.put(
        f"/api/v1/sheets/{sheet['id']}/draft",
        headers={"X-CSRF-Token": csrf},
        json=payload,
    ).json()

    # Manual value 99 MUST remain preserved (never silently changed) with warning raised
    tp_row = next(r for r in saved["strength_entries"] if r["particular_key"] == "total_present")
    assert tp_row["total"] == 99
    assert saved["reconciliation_warning"] is True
    assert saved["reconciliation"]["has_warning"] is True
    assert len(saved["reconciliation"]["warnings"]) >= 1

    # Explicit Calculate Totals action updates totals per formula
    calc = client.post(
        f"/api/v1/sheets/{sheet['id']}/calculate-strength",
        headers={"X-CSRF-Token": csrf},
        json={"strength_entries": saved["strength_entries"]},
    )
    assert calc.status_code == 200
    calc_rows = calc.json()["strength_entries"]
    calc_tp = next(r for r in calc_rows if r["particular_key"] == "total_present")
    assert calc_tp["total"] == 35
    assert calc.json()["reconciliation"]["has_warning"] is False
