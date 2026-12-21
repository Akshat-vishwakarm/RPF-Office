"""Multilingual PDF/Excel report exports, Dashboard aggregation, and OpenCV+Tesseract OCR tests."""

from datetime import date, timedelta
from io import BytesIO

import pypdfium2 as pdfium
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image, ImageDraw, ImageFont

from tests.conftest import login_as


def test_dashboard_live_metrics(client: TestClient):
    login_as(client, "officer_demo")
    res = client.get("/api/v1/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert data["cards"]["total_active_employees"] >= 18
    assert data["cards"]["total_sanctioned_staff"] >= 24
    assert len(data["shift_summaries"]) >= 3
    assert len(data["strength_by_rank"]) >= 4


def test_multilingual_pdf_and_excel_reports(client: TestClient):
    login_as(client, "ipf_demo")
    rosters = client.get("/api/v1/rosters").json()["items"]
    roster_id = rosters[0]["id"]

    for lang in ("en", "hi", "mr"):
        pdf_res = client.get(f"/api/v1/reports/roster/{roster_id}/pdf?lang={lang}")
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-")
        pdf_doc = pdfium.PdfDocument(pdf_res.content)
        assert len(pdf_doc) >= 1

        xl_res = client.get(f"/api/v1/reports/roster/{roster_id}/excel?lang={lang}")
        assert xl_res.status_code == 200
        wb = load_workbook(BytesIO(xl_res.content))
        assert "Duty Chart" in wb.sheetnames

    # Verify all 9 report types
    for rtype in (
        "daily_deployment",
        "monthly_deployment",
        "employee_history",
        "leave_register",
        "rest_register",
        "sick_register",
        "outstation",
        "strength",
        "shift_wise",
    ):
        res = client.get(f"/api/v1/reports/data?report_type={rtype}&lang=hi")
        assert res.status_code == 200, res.text
        assert len(res.json()["headers"]) > 0


def test_ocr_upload_preprocess_verify_and_draft_commit(client: TestClient):
    login_as(client, "officer_demo")
    posts = {p["code"]: p for p in client.get("/api/v1/posts").json()}
    bud_id = posts["BUD"]["id"]
    locs = client.get(f"/api/v1/duty-locations?post_id={bud_id}").json()
    shifts = {s["code"]: s for s in client.get(f"/api/v1/shifts?post_id={bud_id}").json()}
    staff_list = client.get(f"/api/v1/staff?post_id={bud_id}&status=active&page_size=50").json()["items"]

    # Reject invalid file extension
    bad_res = client.post(
        "/api/v1/imports/upload",
        data={"post_id": bud_id, "languages": "eng"},
        files={"file": ("bad.txt", b"not an image", "text/plain")},
    )
    assert bad_res.status_code == 400

    # Generate a synthetic duty chart PNG image cleanly
    img = Image.new("RGB", (1400, 420), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
    draw.text((40, 30), "RPF DUTY CHART DATE: 2027-01-15", fill="black", font=font)
    draw.text((40, 110), "CCTV Control Room | Morning | HC Kiran Pawar", fill="black", font=font)
    draw.text((40, 180), "BUD PF 3 | Night | CT Sanjay Chavan", fill="black", font=font)
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    up_res = client.post(
        "/api/v1/imports/upload",
        data={"post_id": bud_id, "languages": "eng"},
        files={"file": ("demo_chart.png", buf.read(), "image/png")},
    )
    assert up_res.status_code == 201, up_res.text
    job = up_res.json()
    assert job["status"] == "processed"
    assert len(job["rows"]) >= 1
    assert "Kiran" in (job["raw_text"] or "") or "CCTV" in (job["raw_text"] or "")

    # Preview source & preprocessed images work for authorized user
    assert client.get(f"/api/v1/imports/{job['id']}/file?kind=source").status_code == 200
    assert client.get(f"/api/v1/imports/{job['id']}/file?kind=preprocessed").status_code == 200

    # Manual verification of row 0 before committing draft roster
    row_id = job["rows"][0]["id"]
    ver_res = client.put(
        f"/api/v1/imports/{job['id']}/rows/{row_id}",
        json={
            "section_type": "assignment",
            "matched_location_id": locs[1]["id"],
            "matched_shift_id": shifts["MORNING"]["id"],
            "matched_staff_id": staff_list[5]["id"],
            "is_verified": True,
            "verified_notes": "Manually verified by duty officer",
        },
    )
    assert ver_res.status_code == 200, ver_res.text
    assert ver_res.json()["is_verified"] is True

    # Commit verified rows -> creates a DRAFT roster (never auto-published!)
    commit_date = str(date.today() + timedelta(days=12))
    commit_res = client.post(
        f"/api/v1/imports/{job['id']}/commit",
        json={"roster_date": commit_date, "notes": "Imported from scan"},
    )
    assert commit_res.status_code == 200, commit_res.text
    committed = commit_res.json()
    assert committed["status"] == "committed"
    assert committed["created_roster_id"] is not None

    roster = client.get(f"/api/v1/rosters/{committed['created_roster_id']}").json()
    assert roster["status"] == "draft"
    assert roster["assignments"][0]["source_type"] == "ocr_verified"
