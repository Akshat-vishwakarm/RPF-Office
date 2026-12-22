"""Daily Duty Deployment Register endpoints."""

from datetime import date
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import extract, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import (
    assert_post_access,
    get_accessible_posts,
    get_client_ip,
    require_permission,
)
from app.core.database import get_db
from app.core.translations import normalize_lang
from app.models.auth import User
from app.models.register import DailySheet
from app.schemas.sheet import (
    CalculateStrengthRequest,
    DailySheetCreateRequest,
    DailySheetOut,
    DailySheetReviseRequest,
    DailySheetSaveRequest,
    DailySheetSubmitRequest,
    DailySheetSummaryOut,
    ReconciliationReport,
    SheetLookupOut,
    StaffStrengthEntrySchema,
)
from app.services.audit_service import record_audit_log
from app.services.excel_service import build_excel_filename, generate_sheet_excel
from app.services.pdf_service import build_pdf_filename, generate_sheet_pdf_bytes
from app.services.sheet_service import (
    calculate_strength_totals,
    create_blank_sheet,
    load_sheet_with_children,
    retry_sheet_excel,
    revise_sheet,
    save_draft,
    serialize_sheet_out,
    serialize_sheet_summary,
    submit_sheet,
)
from app.services.sheet_template import compute_day_name

router = APIRouter(prefix="/sheets", tags=["Daily Duty Sheets"])


@router.get("/lookup", response_model=SheetLookupOut)
def lookup_sheet(
    post_id: uuid.UUID = Query(...),
    duty_date: date = Query(...),
    user: User = Depends(require_permission("sheets.view")),
    db: Session = Depends(get_db),
) -> SheetLookupOut:
    assert_post_access(db, user, post_id)
    existing = db.scalar(
        select(DailySheet).where(DailySheet.post_id == post_id, DailySheet.duty_date == duty_date)
    )
    return SheetLookupOut(
        exists=existing is not None,
        sheet_id=existing.id if existing else None,
        status=existing.status if existing else None,
        day_name=compute_day_name(duty_date),
    )


@router.get("", response_model=List[DailySheetSummaryOut])
def list_sheets(
    post_id: Optional[uuid.UUID] = Query(default=None),
    sheet_status: Optional[str] = Query(default=None, alias="status"),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    search: Optional[str] = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_permission("sheets.view")),
    db: Session = Depends(get_db),
) -> List[DailySheetSummaryOut]:
    accessible_posts = get_accessible_posts(db, user)
    accessible_ids = [p.id for p in accessible_posts]
    if not accessible_ids:
        return []

    stmt = (
        select(DailySheet)
        .options(selectinload(DailySheet.post))
        .where(DailySheet.post_id.in_(accessible_ids))
        .order_by(DailySheet.duty_date.desc(), DailySheet.updated_at.desc())
    )

    if post_id is not None:
        assert_post_access(db, user, post_id)
        stmt = stmt.where(DailySheet.post_id == post_id)
    if sheet_status:
        stmt = stmt.where(DailySheet.status == sheet_status)
    if date_from is not None:
        stmt = stmt.where(DailySheet.duty_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(DailySheet.duty_date <= date_to)
    if month is not None:
        stmt = stmt.where(extract("month", DailySheet.duty_date) == month)
    if year is not None:
        stmt = stmt.where(extract("year", DailySheet.duty_date) == year)
    if search and search.strip():
        q = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                DailySheet.header_title.ilike(q),
                DailySheet.office_designation.ilike(q),
                DailySheet.day_name.ilike(q),
                DailySheet.excel_filename.ilike(q),
            )
        )

    sheets = db.scalars(stmt.offset(offset).limit(limit)).all()
    return [serialize_sheet_summary(db, s) for s in sheets]


@router.post("", response_model=DailySheetOut, status_code=status.HTTP_201_CREATED)
def create_sheet(
    payload: DailySheetCreateRequest,
    request: Request,
    user: User = Depends(require_permission("sheets.create")),
    db: Session = Depends(get_db),
) -> DailySheetOut:
    post = assert_post_access(db, user, payload.post_id)
    if not post.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create sheets for an inactive RPF post.",
        )
    sheet = create_blank_sheet(
        db,
        post=post,
        duty_date=payload.duty_date,
        user=user,
        ip_address=get_client_ip(request),
    )
    return serialize_sheet_out(db, sheet)


@router.post("/{sheet_id}/calculate-strength")
def calculate_strength(
    sheet_id: uuid.UUID,
    payload: CalculateStrengthRequest,
    user: User = Depends(require_permission("sheets.edit_draft")),
    db: Session = Depends(get_db),
) -> dict:
    sheet = load_sheet_with_children(db, sheet_id)
    assert_post_access(db, user, sheet.post_id)
    updated, report = calculate_strength_totals(payload.strength_entries)
    return {
        "strength_entries": [entry.model_dump() for entry in updated],
        "reconciliation": report.model_dump(),
    }


@router.get("/{sheet_id}", response_model=DailySheetOut)
def get_sheet(
    sheet_id: uuid.UUID,
    user: User = Depends(require_permission("sheets.view")),
    db: Session = Depends(get_db),
) -> DailySheetOut:
    sheet = load_sheet_with_children(db, sheet_id)
    assert_post_access(db, user, sheet.post_id)
    return serialize_sheet_out(db, sheet)


@router.put("/{sheet_id}/draft", response_model=DailySheetOut)
def save_sheet_draft(
    sheet_id: uuid.UUID,
    payload: DailySheetSaveRequest,
    request: Request,
    user: User = Depends(require_permission("sheets.edit_draft")),
    db: Session = Depends(get_db),
) -> DailySheetOut:
    sheet = load_sheet_with_children(db, sheet_id)
    assert_post_access(db, user, sheet.post_id)
    updated = save_draft(
        db,
        sheet=sheet,
        payload=payload,
        user=user,
        ip_address=get_client_ip(request),
    )
    return serialize_sheet_out(db, updated)


@router.post("/{sheet_id}/submit", response_model=DailySheetOut)
def submit_daily_sheet(
    sheet_id: uuid.UUID,
    payload: DailySheetSubmitRequest,
    request: Request,
    user: User = Depends(require_permission("sheets.submit")),
    db: Session = Depends(get_db),
) -> DailySheetOut:
    sheet = load_sheet_with_children(db, sheet_id)
    assert_post_access(db, user, sheet.post_id)
    updated = submit_sheet(
        db,
        sheet=sheet,
        payload=payload,
        user=user,
        ip_address=get_client_ip(request),
    )
    return serialize_sheet_out(db, updated)


@router.post("/{sheet_id}/retry-excel", response_model=DailySheetOut)
def retry_excel_export(
    sheet_id: uuid.UUID,
    request: Request,
    lang: str = Query(default="en"),
    user: User = Depends(require_permission("sheets.submit")),
    db: Session = Depends(get_db),
) -> DailySheetOut:
    sheet = load_sheet_with_children(db, sheet_id)
    assert_post_access(db, user, sheet.post_id)
    updated = retry_sheet_excel(
        db,
        sheet=sheet,
        lang=normalize_lang(lang),
        user=user,
        ip_address=get_client_ip(request),
    )
    return serialize_sheet_out(db, updated)


@router.post("/{sheet_id}/revise", response_model=DailySheetOut)
def revise_submitted_sheet(
    sheet_id: uuid.UUID,
    payload: DailySheetReviseRequest,
    request: Request,
    user: User = Depends(require_permission("sheets.revise")),
    db: Session = Depends(get_db),
) -> DailySheetOut:
    sheet = load_sheet_with_children(db, sheet_id)
    assert_post_access(db, user, sheet.post_id)
    updated = revise_sheet(
        db,
        sheet=sheet,
        payload=payload,
        user=user,
        ip_address=get_client_ip(request),
    )
    return serialize_sheet_out(db, updated)


@router.get("/{sheet_id}/excel")
def download_sheet_excel(
    sheet_id: uuid.UUID,
    request: Request,
    lang: str = Query(default="en"),
    user: User = Depends(require_permission("sheets.export")),
    db: Session = Depends(get_db),
):
    from pathlib import Path
    import tempfile

    sheet = load_sheet_with_children(db, sheet_id)
    assert_post_access(db, user, sheet.post_id)
    norm_lang = normalize_lang(lang)
    filename = build_excel_filename(sheet)

    record_audit_log(
        db,
        user_id=user.id,
        post_id=sheet.post_id,
        sheet_id=sheet.id,
        action="report.excel_downloaded",
        details={"lang": norm_lang, "filename": filename},
        ip_address=get_client_ip(request),
    )
    db.commit()

    # Use stored private Excel artifact when requesting submitted English copy if present
    if norm_lang == "en" and sheet.excel_file_path and sheet.excel_status == "generated":
        stored = Path(sheet.excel_file_path)
        if stored.exists():
            return FileResponse(
                path=str(stored),
                filename=filename,
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    generate_sheet_excel(sheet, lang=norm_lang, output_path=tmp_path)
    content = tmp_path.read_bytes()
    tmp_path.unlink(missing_ok=True)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{sheet_id}/pdf")
def download_sheet_pdf(
    sheet_id: uuid.UUID,
    request: Request,
    lang: str = Query(default="en"),
    user: User = Depends(require_permission("sheets.export")),
    db: Session = Depends(get_db),
) -> Response:
    sheet = load_sheet_with_children(db, sheet_id)
    assert_post_access(db, user, sheet.post_id)
    norm_lang = normalize_lang(lang)
    filename = build_pdf_filename(sheet)
    pdf_bytes = generate_sheet_pdf_bytes(sheet, lang=norm_lang)

    record_audit_log(
        db,
        user_id=user.id,
        post_id=sheet.post_id,
        sheet_id=sheet.id,
        action="report.pdf_downloaded",
        details={"lang": norm_lang, "filename": filename},
        ip_address=get_client_ip(request),
    )
    db.commit()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
