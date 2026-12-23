"""Business logic for creating, validating, saving, submitting, and revising Daily Sheets."""

import uuid
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.auth import User
from app.models.mixins import utc_now
from app.models.register import (
    DailySheet,
    DutyEntry,
    LeaveEntry,
    Post,
    RestEntry,
    SheetRevision,
    SickOverstayEntry,
    StaffStrengthEntry,
)
from app.schemas.sheet import (
    DailySheetOut,
    DailySheetPayloadBase,
    DailySheetReviseRequest,
    DailySheetSaveRequest,
    DailySheetSubmitRequest,
    DailySheetSummaryOut,
    DutyEntrySchema,
    LeaveEntrySchema,
    OutstationItemSchema,
    ReconciliationReport,
    RestEntrySchema,
    SheetRevisionOut,
    SickOverstayEntrySchema,
    StaffStrengthEntrySchema,
)
from app.services.audit_service import record_audit_log
from app.services.excel_service import generate_sheet_excel
from app.services.sheet_template import (
    ADDITIONAL_DUTY_ROWS,
    DEFAULT_LEAVE_ROW_COUNT,
    DEFAULT_OUTSTATION_SLOTS,
    DEFAULT_REST_ROW_COUNT,
    DEFAULT_SICK_ROW_COUNT,
    MAIN_DUTY_ROWS,
    STRENGTH_ROWS,
    build_default_header_title,
    compute_day_name,
    default_night_shift_date_label,
)


def evaluate_reconciliation(
    strength_entries: List[StaffStrengthEntry] | List[StaffStrengthEntrySchema],
) -> ReconciliationReport:
    """Validate row totals and accounting rules without modifying manual figures."""
    warnings: List[str] = []
    by_key: Dict[str, Any] = {entry.particular_key: entry for entry in strength_entries}
    ranks = ("ipf", "si", "asi", "hc", "ct")

    for entry in strength_entries:
        rank_values = [getattr(entry, rank) for rank in ranks]
        entered_ranks = [val for val in rank_values if val is not None]
        if entered_ranks and entry.total is not None:
            computed_sum = sum(val or 0 for val in rank_values)
            if computed_sum != entry.total:
                warnings.append(
                    f"Row '{entry.particular_label}': rank sum ({computed_sum}) differs from Total ({entry.total})."
                )

    required_keys = ("present", "rest_cr", "leave", "sick", "os_absent", "total_present")
    if all(k in by_key for k in required_keys):
        present_row = by_key["present"]
        rest_row = by_key["rest_cr"]
        leave_row = by_key["leave"]
        sick_row = by_key["sick"]
        os_row = by_key["os_absent"]
        total_present_row = by_key["total_present"]

        for field in (*ranks, "total"):
            p_val = getattr(present_row, field)
            tp_val = getattr(total_present_row, field)
            if p_val is not None and tp_val is not None:
                deduction = (
                    (getattr(rest_row, field) or 0)
                    + (getattr(leave_row, field) or 0)
                    + (getattr(sick_row, field) or 0)
                    + (getattr(os_row, field) or 0)
                )
                expected = p_val - deduction
                if tp_val != expected:
                    warnings.append(
                        f"Column '{field.upper()}': Present ({p_val}) - Deductions ({deduction}) = {expected}, but Total Present is {tp_val}."
                    )

    return ReconciliationReport(has_warning=len(warnings) > 0, warnings=warnings)


def calculate_strength_totals(
    strength_entries: List[StaffStrengthEntrySchema],
) -> Tuple[List[StaffStrengthEntrySchema], ReconciliationReport]:
    """Explicit calculation invoked only when the user presses Calculate Totals."""
    ranks = ("ipf", "si", "asi", "hc", "ct")
    cloned = [entry.model_copy(deep=True) for entry in strength_entries]
    by_key = {entry.particular_key: entry for entry in cloned}

    # 1. Calculate each row total for non-derived rows first
    for entry in cloned:
        if entry.particular_key == "total_present":
            continue
        values = [getattr(entry, rank) for rank in ranks]
        if any(v is not None for v in values):
            entry.total = sum(v or 0 for v in values)

    # 2. Compute Total Present per rank using Present - (R+CR + Leave + Sick + OS/Absent)
    if all(k in by_key for k in ("present", "rest_cr", "leave", "sick", "os_absent", "total_present")):
        present_row = by_key["present"]
        rest_row = by_key["rest_cr"]
        leave_row = by_key["leave"]
        sick_row = by_key["sick"]
        os_row = by_key["os_absent"]
        tp_row = by_key["total_present"]

        has_any_present = any(getattr(present_row, rank) is not None for rank in ranks)
        if has_any_present:
            for rank in ranks:
                p_val = getattr(present_row, rank) or 0
                deduction = (
                    (getattr(rest_row, rank) or 0)
                    + (getattr(leave_row, rank) or 0)
                    + (getattr(sick_row, rank) or 0)
                    + (getattr(os_row, rank) or 0)
                )
                setattr(tp_row, rank, p_val - deduction)
            tp_row.total = sum(getattr(tp_row, rank) or 0 for rank in ranks)
        elif present_row.total is not None:
            deduction = (
                (rest_row.total or 0)
                + (leave_row.total or 0)
                + (sick_row.total or 0)
                + (os_row.total or 0)
            )
            tp_row.total = present_row.total - deduction

    report = evaluate_reconciliation(cloned)
    return cloned, report


def _lookup_usernames(db: Session, user_ids: List[uuid.UUID]) -> Dict[uuid.UUID, str]:
    clean_ids = [uid for uid in set(user_ids) if uid is not None]
    if not clean_ids:
        return {}
    users = db.scalars(select(User).where(User.id.in_(clean_ids))).all()
    return {u.id: u.full_name for u in users}


def serialize_sheet_summary(db: Session, sheet: DailySheet) -> DailySheetSummaryOut:
    uids = [sheet.created_by]
    if sheet.submitted_by:
        uids.append(sheet.submitted_by)
    names = _lookup_usernames(db, uids)
    return DailySheetSummaryOut(
        id=sheet.id,
        post_id=sheet.post_id,
        post_code=sheet.post.code,
        post_name=sheet.post.name,
        duty_date=sheet.duty_date,
        day_name=sheet.day_name,
        status=sheet.status,
        version=sheet.version,
        current_revision_no=sheet.current_revision_no,
        reconciliation_warning=sheet.reconciliation_warning,
        is_demo_data=sheet.is_demo_data,
        created_by=sheet.created_by,
        created_by_name=names.get(sheet.created_by, "Unknown"),
        submitted_by=sheet.submitted_by,
        submitted_by_name=names.get(sheet.submitted_by) if sheet.submitted_by else None,
        submitted_at=sheet.submitted_at,
        excel_filename=sheet.excel_filename,
        excel_status=sheet.excel_status,
        excel_error=sheet.excel_error,
        excel_generated_at=sheet.excel_generated_at,
        created_at=sheet.created_at,
        updated_at=sheet.updated_at,
    )


def serialize_sheet_out(db: Session, sheet: DailySheet) -> DailySheetOut:
    summary = serialize_sheet_summary(db, sheet)
    rev_actors = [rev.actor_id for rev in sheet.revisions]
    actor_names = _lookup_usernames(db, rev_actors)
    reconciliation = evaluate_reconciliation(sheet.strength_entries)

    return DailySheetOut(
        **summary.model_dump(),
        header_title=sheet.header_title,
        office_designation=sheet.office_designation,
        night_shift_label=sheet.night_shift_label,
        night_shift_date_label=sheet.night_shift_date_label,
        morning_shift_label=sheet.morning_shift_label,
        evening_shift_label=sheet.evening_shift_label,
        duty_entries=[
            DutyEntrySchema(
                id=e.id,
                section=e.section,
                row_order=e.row_order,
                serial_label=e.serial_label,
                beat_name=e.beat_name,
                beat_subtext=e.beat_subtext,
                is_merged_shifts=e.is_merged_shifts,
                is_outstation_list=e.is_outstation_list,
                shift_1_text=e.shift_1_text,
                shift_2_text=e.shift_2_text,
                shift_3_text=e.shift_3_text,
                merged_text=e.merged_text,
                outstation_items=[OutstationItemSchema(**item) for item in (e.outstation_items or [])],
            )
            for e in sorted(sheet.duty_entries, key=lambda x: x.row_order)
        ],
        rest_entries=[
            RestEntrySchema.model_validate(e, from_attributes=True)
            for e in sorted(sheet.rest_entries, key=lambda x: x.row_order)
        ],
        leave_entries=[
            LeaveEntrySchema.model_validate(e, from_attributes=True)
            for e in sorted(sheet.leave_entries, key=lambda x: x.row_order)
        ],
        sick_entries=[
            SickOverstayEntrySchema.model_validate(e, from_attributes=True)
            for e in sorted(sheet.sick_entries, key=lambda x: x.row_order)
        ],
        strength_entries=[
            StaffStrengthEntrySchema.model_validate(e, from_attributes=True)
            for e in sorted(sheet.strength_entries, key=lambda x: x.row_order)
        ],
        revisions=[
            SheetRevisionOut(
                id=r.id,
                revision_no=r.revision_no,
                reason=r.reason,
                actor_id=r.actor_id,
                actor_username=actor_names.get(r.actor_id, "Unknown"),
                snapshot_json=r.snapshot_json,
                created_at=r.created_at,
            )
            for r in sorted(sheet.revisions, key=lambda x: x.revision_no, reverse=True)
        ],
        reconciliation=reconciliation,
    )


def build_sheet_snapshot(sheet: DailySheet) -> Dict[str, Any]:
    """Capture complete register state before overwriting during revision."""
    return {
        "header_title": sheet.header_title,
        "office_designation": sheet.office_designation,
        "night_shift_label": sheet.night_shift_label,
        "night_shift_date_label": sheet.night_shift_date_label,
        "morning_shift_label": sheet.morning_shift_label,
        "evening_shift_label": sheet.evening_shift_label,
        "status": sheet.status,
        "version": sheet.version,
        "duty_entries": [
            {
                "section": e.section,
                "row_order": e.row_order,
                "serial_label": e.serial_label,
                "beat_name": e.beat_name,
                "beat_subtext": e.beat_subtext,
                "is_merged_shifts": e.is_merged_shifts,
                "is_outstation_list": e.is_outstation_list,
                "shift_1_text": e.shift_1_text,
                "shift_2_text": e.shift_2_text,
                "shift_3_text": e.shift_3_text,
                "merged_text": e.merged_text,
                "outstation_items": e.outstation_items or [],
            }
            for e in sorted(sheet.duty_entries, key=lambda x: x.row_order)
        ],
        "rest_entries": [
            {
                "row_order": e.row_order,
                "serial_no": e.serial_no,
                "employee_name": e.employee_name,
                "type_period": e.type_period,
                "from_to": e.from_to,
            }
            for e in sorted(sheet.rest_entries, key=lambda x: x.row_order)
        ],
        "leave_entries": [
            {
                "row_order": e.row_order,
                "serial_no": e.serial_no,
                "employee_name": e.employee_name,
                "type_period": e.type_period,
                "from_to": e.from_to,
            }
            for e in sorted(sheet.leave_entries, key=lambda x: x.row_order)
        ],
        "sick_entries": [
            {
                "row_order": e.row_order,
                "serial_no": e.serial_no,
                "employee_name": e.employee_name,
                "status_period": e.status_period,
                "from_to": e.from_to,
            }
            for e in sorted(sheet.sick_entries, key=lambda x: x.row_order)
        ],
        "strength_entries": [
            {
                "row_order": e.row_order,
                "particular_key": e.particular_key,
                "particular_label": e.particular_label,
                "ipf": e.ipf,
                "si": e.si,
                "asi": e.asi,
                "hc": e.hc,
                "ct": e.ct,
                "total": e.total,
            }
            for e in sorted(sheet.strength_entries, key=lambda x: x.row_order)
        ],
    }


def load_sheet_with_children(db: Session, sheet_id: uuid.UUID) -> DailySheet:
    sheet = db.scalar(
        select(DailySheet)
        .options(
            selectinload(DailySheet.post),
            selectinload(DailySheet.duty_entries),
            selectinload(DailySheet.rest_entries),
            selectinload(DailySheet.leave_entries),
            selectinload(DailySheet.sick_entries),
            selectinload(DailySheet.strength_entries),
            selectinload(DailySheet.revisions),
        )
        .where(DailySheet.id == sheet_id)
        .execution_options(populate_existing=True)
    )
    if not sheet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Daily duty sheet not found",
        )
    return sheet


def create_blank_sheet(
    db: Session,
    *,
    post: Post,
    duty_date: date,
    user: User,
    ip_address: Optional[str] = None,
) -> DailySheet:
    existing = db.scalar(
        select(DailySheet).where(DailySheet.post_id == post.id, DailySheet.duty_date == duty_date)
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "A daily duty sheet already exists for this post and date.",
                "existing_sheet_id": str(existing.id),
                "status": existing.status,
            },
        )

    sheet = DailySheet(
        post_id=post.id,
        duty_date=duty_date,
        day_name=compute_day_name(duty_date),
        header_title=build_default_header_title(post.name),
        office_designation=post.office_designation,
        night_shift_label="19:00 TO 07:00",
        night_shift_date_label=default_night_shift_date_label(duty_date),
        morning_shift_label="07:00 TO 15:00",
        evening_shift_label="15:00 TO 23:00",
        status="draft",
        version=1,
        current_revision_no=0,
        reconciliation_warning=False,
        created_by=user.id,
    )

    row_order = 1
    for row in MAIN_DUTY_ROWS:
        sheet.duty_entries.append(
            DutyEntry(
                section="main",
                row_order=row_order,
                serial_label=row["serial_label"],
                beat_name=row["beat_name"],
                beat_subtext="",
                is_merged_shifts=False,
                is_outstation_list=False,
                shift_1_text="",
                shift_2_text="",
                shift_3_text="",
                merged_text="",
                outstation_items=[],
            )
        )
        row_order += 1

    for row in ADDITIONAL_DUTY_ROWS:
        out_items = (
            [{"serial": f"{i:02d}", "text": ""} for i in range(1, DEFAULT_OUTSTATION_SLOTS + 1)]
            if row["is_outstation_list"]
            else []
        )
        sheet.duty_entries.append(
            DutyEntry(
                section="additional",
                row_order=row_order,
                serial_label=row["serial_label"],
                beat_name=row["beat_name"],
                beat_subtext=row["beat_subtext"],
                is_merged_shifts=row["is_merged_shifts"],
                is_outstation_list=row["is_outstation_list"],
                shift_1_text="",
                shift_2_text="",
                shift_3_text="",
                merged_text="",
                outstation_items=out_items,
            )
        )
        row_order += 1

    for i in range(1, DEFAULT_REST_ROW_COUNT + 1):
        sheet.rest_entries.append(
            RestEntry(row_order=i, serial_no=i, employee_name="", type_period="", from_to="")
        )

    for i in range(1, DEFAULT_LEAVE_ROW_COUNT + 1):
        sheet.leave_entries.append(
            LeaveEntry(row_order=i, serial_no=i, employee_name="", type_period="", from_to="")
        )

    for i in range(1, DEFAULT_SICK_ROW_COUNT + 1):
        sheet.sick_entries.append(
            SickOverstayEntry(row_order=i, serial_no=i, employee_name="", status_period="", from_to="")
        )

    for idx, srow in enumerate(STRENGTH_ROWS, start=1):
        sheet.strength_entries.append(
            StaffStrengthEntry(
                row_order=idx,
                particular_key=srow["key"],
                particular_label=srow["label"],
                ipf=None,
                si=None,
                asi=None,
                hc=None,
                ct=None,
                total=None,
            )
        )

    db.add(sheet)
    db.flush()
    record_audit_log(
        db,
        user_id=user.id,
        post_id=post.id,
        sheet_id=sheet.id,
        action="sheet.created",
        details={"duty_date": str(duty_date), "post_code": post.code},
        ip_address=ip_address,
    )
    db.commit()
    return load_sheet_with_children(db, sheet.id)


def apply_sheet_payload(sheet: DailySheet, payload: DailySheetPayloadBase) -> None:
    """Replace child collections and header fields from validated user input without touching auto-calculations."""
    sheet.header_title = payload.header_title.strip()
    sheet.office_designation = payload.office_designation.strip()
    sheet.night_shift_label = payload.night_shift_label.strip()
    sheet.night_shift_date_label = payload.night_shift_date_label.strip()
    sheet.morning_shift_label = payload.morning_shift_label.strip()
    sheet.evening_shift_label = payload.evening_shift_label.strip()

    sheet.duty_entries.clear()
    for idx, d in enumerate(sorted(payload.duty_entries, key=lambda x: x.row_order), start=1):
        sheet.duty_entries.append(
            DutyEntry(
                section=d.section,
                row_order=idx,
                serial_label=d.serial_label,
                beat_name=d.beat_name,
                beat_subtext=d.beat_subtext,
                is_merged_shifts=d.is_merged_shifts,
                is_outstation_list=d.is_outstation_list,
                shift_1_text=d.shift_1_text,
                shift_2_text=d.shift_2_text,
                shift_3_text=d.shift_3_text,
                merged_text=d.merged_text,
                outstation_items=[item.model_dump() for item in d.outstation_items],
            )
        )

    sheet.rest_entries.clear()
    for idx, r in enumerate(sorted(payload.rest_entries, key=lambda x: x.row_order), start=1):
        sheet.rest_entries.append(
            RestEntry(
                row_order=idx,
                serial_no=idx,
                employee_name=r.employee_name,
                type_period=r.type_period,
                from_to=r.from_to,
            )
        )

    sheet.leave_entries.clear()
    for idx, lv in enumerate(sorted(payload.leave_entries, key=lambda x: x.row_order), start=1):
        sheet.leave_entries.append(
            LeaveEntry(
                row_order=idx,
                serial_no=idx,
                employee_name=lv.employee_name,
                type_period=lv.type_period,
                from_to=lv.from_to,
            )
        )

    sheet.sick_entries.clear()
    for idx, sk in enumerate(sorted(payload.sick_entries, key=lambda x: x.row_order), start=1):
        sheet.sick_entries.append(
            SickOverstayEntry(
                row_order=idx,
                serial_no=idx,
                employee_name=sk.employee_name,
                status_period=sk.status_period,
                from_to=sk.from_to,
            )
        )

    sheet.strength_entries.clear()
    for idx, st in enumerate(sorted(payload.strength_entries, key=lambda x: x.row_order), start=1):
        sheet.strength_entries.append(
            StaffStrengthEntry(
                row_order=idx,
                particular_key=st.particular_key,
                particular_label=st.particular_label,
                ipf=st.ipf,
                si=st.si,
                asi=st.asi,
                hc=st.hc,
                ct=st.ct,
                total=st.total,
            )
        )

    reconciliation = evaluate_reconciliation(sheet.strength_entries)
    sheet.reconciliation_warning = reconciliation.has_warning


def save_draft(
    db: Session,
    *,
    sheet: DailySheet,
    payload: DailySheetSaveRequest,
    user: User,
    ip_address: Optional[str] = None,
) -> DailySheet:
    if sheet.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submitted sheets cannot be saved as draft; authorized revision is required.",
        )
    if payload.version != sheet.version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Version conflict: sheet was updated by another session (expected v{sheet.version}, got v{payload.version}).",
        )

    apply_sheet_payload(sheet, payload)
    sheet.version += 1
    sheet.updated_at = utc_now()

    record_audit_log(
        db,
        user_id=user.id,
        post_id=sheet.post_id,
        sheet_id=sheet.id,
        action="sheet.draft_saved",
        details={"version": sheet.version},
        ip_address=ip_address,
    )
    db.commit()
    return load_sheet_with_children(db, sheet.id)


def _run_excel_generation(
    db: Session,
    *,
    sheet: DailySheet,
    lang: str,
    user: User,
    ip_address: Optional[str] = None,
    generator_hook=None,
) -> DailySheet:
    """Attempt private Excel generation after sheet commit without losing committed sheet state."""
    try:
        file_path, filename = generate_sheet_excel(sheet, lang=lang, generator_hook=generator_hook)
        sheet.excel_file_path = str(file_path)
        sheet.excel_filename = filename
        sheet.excel_status = "generated"
        sheet.excel_error = None
        sheet.excel_generated_at = utc_now()
        record_audit_log(
            db,
            user_id=user.id,
            post_id=sheet.post_id,
            sheet_id=sheet.id,
            action="sheet.excel_generated",
            details={"filename": filename, "lang": lang},
            ip_address=ip_address,
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        persisted = load_sheet_with_children(db, sheet.id)
        persisted.excel_status = "failed"
        persisted.excel_error = str(exc)[:1500]
        record_audit_log(
            db,
            user_id=user.id,
            post_id=persisted.post_id,
            sheet_id=persisted.id,
            action="sheet.excel_failed",
            details={"error": str(exc)[:500], "lang": lang},
            ip_address=ip_address,
        )
        db.commit()
        return load_sheet_with_children(db, persisted.id)

    return load_sheet_with_children(db, sheet.id)


def submit_sheet(
    db: Session,
    *,
    sheet: DailySheet,
    payload: DailySheetSubmitRequest,
    user: User,
    ip_address: Optional[str] = None,
    generator_hook=None,
) -> DailySheet:
    if sheet.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This sheet is already submitted.",
        )

    if payload.sheet_data is not None:
        if payload.sheet_data.version != sheet.version:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Version conflict: sheet was updated by another session (expected v{sheet.version}, got v{payload.sheet_data.version}).",
            )
        apply_sheet_payload(sheet, payload.sheet_data)

    sheet.status = "submitted"
    sheet.submitted_by = user.id
    sheet.submitted_at = utc_now()
    sheet.version += 1
    sheet.updated_at = utc_now()

    record_audit_log(
        db,
        user_id=user.id,
        post_id=sheet.post_id,
        sheet_id=sheet.id,
        action="sheet.submitted",
        details={
            "version": sheet.version,
            "duty_date": str(sheet.duty_date),
            "reconciliation_warning": sheet.reconciliation_warning,
        },
        ip_address=ip_address,
    )
    # Commit PostgreSQL database state BEFORE attempting Excel export so sheet data is never lost
    db.commit()
    committed_sheet = load_sheet_with_children(db, sheet.id)

    return _run_excel_generation(
        db,
        sheet=committed_sheet,
        lang=payload.lang,
        user=user,
        ip_address=ip_address,
        generator_hook=generator_hook,
    )


def retry_sheet_excel(
    db: Session,
    *,
    sheet: DailySheet,
    lang: str,
    user: User,
    ip_address: Optional[str] = None,
    generator_hook=None,
) -> DailySheet:
    if sheet.status == "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Excel archival runs on submitted or revised sheets.",
        )
    return _run_excel_generation(
        db,
        sheet=sheet,
        lang=lang,
        user=user,
        ip_address=ip_address,
        generator_hook=generator_hook,
    )


def revise_sheet(
    db: Session,
    *,
    sheet: DailySheet,
    payload: DailySheetReviseRequest,
    user: User,
    ip_address: Optional[str] = None,
    generator_hook=None,
) -> DailySheet:
    if sheet.status not in ("submitted", "revised"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only submitted or revised sheets require an authorized revision.",
        )
    if payload.sheet_data.version != sheet.version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Version conflict: expected v{sheet.version}, got v{payload.sheet_data.version}.",
        )

    prior_snapshot = build_sheet_snapshot(sheet)
    next_revision_no = sheet.current_revision_no + 1

    rev = SheetRevision(
        sheet_id=sheet.id,
        revision_no=next_revision_no,
        reason=payload.reason.strip(),
        actor_id=user.id,
        snapshot_json=prior_snapshot,
    )
    sheet.revisions.append(rev)
    db.add(rev)

    apply_sheet_payload(sheet, payload.sheet_data)
    sheet.status = "revised"
    sheet.current_revision_no = next_revision_no
    sheet.version += 1
    sheet.updated_at = utc_now()

    record_audit_log(
        db,
        user_id=user.id,
        post_id=sheet.post_id,
        sheet_id=sheet.id,
        action="sheet.revised",
        details={
            "revision_no": next_revision_no,
            "reason": payload.reason.strip(),
            "version": sheet.version,
        },
        ip_address=ip_address,
    )
    db.commit()
    committed_sheet = load_sheet_with_children(db, sheet.id)

    return _run_excel_generation(
        db,
        sheet=committed_sheet,
        lang=payload.lang,
        user=user,
        ip_address=ip_address,
        generator_hook=generator_hook,
    )
