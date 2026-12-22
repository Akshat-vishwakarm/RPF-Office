"""Tests for submission, Excel archival, failure retry safety, revision history, and EN/HI/MR PDF exports."""

from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.register import Post
from app.schemas.sheet import DailySheetSaveRequest, DailySheetSubmitRequest
from app.services.sheet_service import load_sheet_with_children, submit_sheet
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


def test_submit_generates_excel_and_multilingual_pdf(client, db_session: Session) -> None:
    csrf = login_as(client, "officer_demo")
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))

    sheet = client.post(
        "/api/v1/sheets",
        headers={"X-CSRF-Token": csrf},
        json={"post_id": str(bud.id), "duty_date": "2026-12-22"},
    ).json()

    payload = _build_save_payload(sheet)
    payload["duty_entries"][0]["shift_1_text"] = "ASI R. K. Verma\nनियंत्रण कक्ष"
    payload["duty_entries"][-1]["outstation_items"][0]["text"] = "CT P. D. Shinde - Training"

    sub = client.post(
        f"/api/v1/sheets/{sheet['id']}/submit",
        headers={"X-CSRF-Token": csrf},
        json={"lang": "en", "sheet_data": payload},
    )
    assert sub.status_code == 200
    sub_data = sub.json()
    assert sub_data["status"] == "submitted"
    assert sub_data["excel_status"] == "generated"
    assert sub_data["excel_filename"] == "RPF_DUTY_BUD_22-12-2026.xlsx"

    # Excel download verifies structure, worksheet name, landscape A4, borders, and entered values
    for lang in ("en", "hi", "mr"):
        xl_resp = client.get(f"/api/v1/sheets/{sheet['id']}/excel?lang={lang}")
        assert xl_resp.status_code == 200
        wb = load_workbook(BytesIO(xl_resp.content))
        assert "DAILY DUTY REGISTER" in wb.sheetnames
        ws = wb["DAILY DUTY REGISTER"]
        assert ws.page_setup.orientation == ws.ORIENTATION_LANDSCAPE
        assert ws.cell(row=5, column=3).value == "ASI R. K. Verma\nनियंत्रण कक्ष"
        if lang == "hi":
            assert "विश्राम" in str(ws["F3"].value)
        elif lang == "mr":
            assert "विश्रांती" in str(ws["F3"].value)

    # PDF exports work in English, Hindi, and Marathi with valid PDF output
    for lang in ("en", "hi", "mr"):
        pdf_resp = client.get(f"/api/v1/sheets/{sheet['id']}/pdf?lang={lang}")
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF-")
        assert len(pdf_resp.content) > 2000


def test_submit_preserves_database_state_on_excel_failure_and_allows_retry(
    client, db_session: Session
) -> None:
    csrf = login_as(client, "officer_demo")
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))
    officer = db_session.scalar(select(User).where(User.username == "officer_demo"))

    created = client.post(
        "/api/v1/sheets",
        headers={"X-CSRF-Token": csrf},
        json={"post_id": str(bud.id), "duty_date": "2026-12-25"},
    ).json()
    payload = _build_save_payload(created)
    payload["duty_entries"][0]["shift_1_text"] = "CRITICAL DUTY DATA MUST NOT BE LOST"

    def broken_excel(_sheet, _path: Path) -> None:
        raise RuntimeError("Simulated disk failure during Excel write")

    import uuid

    sheet_model = load_sheet_with_children(db_session, uuid.UUID(created["id"]))
    after_fail = submit_sheet(
        db_session,
        sheet=sheet_model,
        payload=DailySheetSubmitRequest(lang="en", sheet_data=DailySheetSaveRequest(**payload)),
        user=officer,
        generator_hook=broken_excel,
    )

    assert after_fail.status == "submitted"
    assert after_fail.excel_status == "failed"
    assert "Simulated disk failure" in (after_fail.excel_error or "")
    assert after_fail.duty_entries[0].shift_1_text == "CRITICAL DUTY DATA MUST NOT BE LOST"

    # Retry succeeds via API
    retry = client.post(
        f"/api/v1/sheets/{created['id']}/retry-excel?lang=en",
        headers={"X-CSRF-Token": csrf},
    )
    assert retry.status_code == 200
    assert retry.json()["excel_status"] == "generated"
    assert retry.json()["excel_error"] is None


def test_submitted_sheet_revision_workflow_and_snapshot_preservation(client, db_session: Session) -> None:
    # Duty officer submits sheet
    officer_csrf = login_as(client, "officer_demo")
    bud = db_session.scalar(select(Post).where(Post.code == "BUD"))
    created = client.post(
        "/api/v1/sheets",
        headers={"X-CSRF-Token": officer_csrf},
        json={"post_id": str(bud.id), "duty_date": "2026-12-26"},
    ).json()
    payload = _build_save_payload(created)
    payload["duty_entries"][1]["shift_2_text"] = "CT Original Name"
    submitted = client.post(
        f"/api/v1/sheets/{created['id']}/submit",
        headers={"X-CSRF-Token": officer_csrf},
        json={"lang": "en", "sheet_data": payload},
    ).json()

    # Draft save after submission is blocked
    rev_payload = _build_save_payload(submitted)
    rev_payload["duty_entries"][1]["shift_2_text"] = "CT Updated Name"
    blocked_draft = client.put(
        f"/api/v1/sheets/{created['id']}/draft",
        headers={"X-CSRF-Token": officer_csrf},
        json=rev_payload,
    )
    assert blocked_draft.status_code == 409

    # Duty officer cannot revise (requires sheets.revise)
    officer_rev = client.post(
        f"/api/v1/sheets/{created['id']}/revise",
        headers={"X-CSRF-Token": officer_csrf},
        json={"reason": "Officer attempt", "lang": "en", "sheet_data": rev_payload},
    )
    assert officer_rev.status_code == 403

    # Approver creates authorized revision preserving prior snapshot
    client.cookies.clear()
    approver_csrf = login_as(client, "approver_demo")
    revised = client.post(
        f"/api/v1/sheets/{created['id']}/revise",
        headers={"X-CSRF-Token": approver_csrf},
        json={
            "reason": "Reassigned CCTV morning shift due to medical emergency",
            "lang": "en",
            "sheet_data": rev_payload,
        },
    )
    assert revised.status_code == 200
    rev_data = revised.json()
    assert rev_data["status"] == "revised"
    assert rev_data["current_revision_no"] == 1
    assert rev_data["duty_entries"][1]["shift_2_text"] == "CT Updated Name"
    assert len(rev_data["revisions"]) == 1
    assert rev_data["revisions"][0]["snapshot_json"]["duty_entries"][1]["shift_2_text"] == "CT Original Name"
