"""OCR Duty Chart upload, preview, manual verification, and draft-roster creation endpoints."""

import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.config import get_settings
from app.core.database import get_db
from app.middleware.rate_limit import SlidingWindowRateLimiter, client_ip_from_request
from app.models.roster import Assignment, Roster
from app.models.system import ImportJob, RosterImportRow
from app.schemas.system import ImportCommitRequest, ImportJobOut, ImportRowOut, ImportRowUpdate
from app.services.audit_service import record_audit_log
from app.services.conflict_service import check_assignment_conflicts
from app.services.ocr_service import process_uploaded_duty_chart

router = APIRouter(prefix="/imports", tags=["OCR Imports"])

_settings = get_settings()
upload_rate_limiter = SlidingWindowRateLimiter(
    max_attempts=_settings.UPLOAD_RATE_LIMIT_MAX_ATTEMPTS,
    window_seconds=_settings.UPLOAD_RATE_LIMIT_WINDOW_SECONDS,
)


def _serialize_job(job: ImportJob) -> ImportJobOut:
    return ImportJobOut(
        id=job.id,
        post_id=job.post_id,
        uploaded_by=job.uploaded_by,
        original_filename=job.original_filename,
        mime_type=job.mime_type,
        file_size_bytes=job.file_size_bytes,
        ocr_languages=job.ocr_languages,
        status=job.status,
        detected_date=job.detected_date,
        raw_text=job.raw_text,
        confidence_avg=job.confidence_avg,
        error_message=job.error_message,
        retention_expires_at=job.retention_expires_at,
        created_roster_id=job.created_roster_id,
        created_at=job.created_at,
        updated_at=job.updated_at,
        rows=[
            ImportRowOut(
                id=r.id,
                row_index=r.row_index,
                section_type=r.section_type,
                raw_line=r.raw_line,
                detected_location=r.detected_location,
                matched_location_id=r.matched_location_id,
                detected_shift=r.detected_shift,
                matched_shift_id=r.matched_shift_id,
                detected_rank=r.detected_rank,
                detected_staff_name=r.detected_staff_name,
                matched_staff_id=r.matched_staff_id,
                detected_category=r.detected_category,
                confidence_score=r.confidence_score,
                is_uncertain=r.is_uncertain,
                uncertain_fields=list(r.uncertain_fields or []),
                is_verified=r.is_verified,
                verified_notes=r.verified_notes,
            )
            for r in job.rows
        ],
    )


@router.get("", response_model=List[ImportJobOut])
def list_import_jobs(
    post_id: Optional[uuid.UUID] = Query(default=None),
    ctx: CurrentUserContext = Depends(require_permissions("imports:view")),
    db: Session = Depends(get_db),
) -> List[ImportJobOut]:
    stmt = select(ImportJob)
    if post_id:
        ensure_post_access(ctx, post_id)
        stmt = stmt.where(ImportJob.post_id == post_id)
    elif not (ctx.user.can_access_all_posts or "admin" in ctx.role_codes):
        if not ctx.post_ids:
            return []
        stmt = stmt.where(ImportJob.post_id.in_(ctx.post_ids))
    jobs = db.scalars(stmt.order_by(ImportJob.created_at.desc()).limit(30)).all()
    return [_serialize_job(j) for j in jobs]


@router.post("/upload", response_model=ImportJobOut, status_code=status.HTTP_201_CREATED)
async def upload_duty_chart(
    request: Request,
    post_id: uuid.UUID = Form(...),
    languages: str = Form(default="eng+hin+mar"),
    file: UploadFile = File(...),
    ctx: CurrentUserContext = Depends(require_permissions("imports:create")),
    db: Session = Depends(get_db),
) -> ImportJobOut:
    """Upload a JPG/JPEG/PNG/PDF paper chart, preprocess with OpenCV, and extract rows via Tesseract."""
    ensure_post_access(ctx, post_id)
    upload_rate_limiter.check_and_record(f"upload:{ctx.id}")

    job = await process_uploaded_duty_chart(
        db,
        post_id=post_id,
        user_id=ctx.id,
        upload_file=file,
        languages=languages,
    )
    record_audit_log(
        db,
        action="import.uploaded_ocr",
        entity_type="import_job",
        entity_id=job.id,
        user_id=ctx.id,
        post_id=post_id,
        metadata={
            "filename": job.original_filename,
            "languages": job.ocr_languages,
            "rows_extracted": len(job.rows),
        },
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    return _serialize_job(job)


@router.get("/{job_id}", response_model=ImportJobOut)
def get_import_job(
    job_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(require_permissions("imports:view")),
    db: Session = Depends(get_db),
) -> ImportJobOut:
    job = db.get(ImportJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")
    ensure_post_access(ctx, job.post_id)
    return _serialize_job(job)


@router.get("/{job_id}/file")
def get_import_source_file(
    job_id: uuid.UUID,
    kind: str = Query(default="source", pattern="^(source|preprocessed)$"),
    ctx: CurrentUserContext = Depends(require_permissions("imports:view")),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Serve stored OCR source/preprocessed artifact only to authorized post users."""
    job = db.get(ImportJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")
    ensure_post_access(ctx, job.post_id)

    target = Path(job.preprocessed_path if kind == "preprocessed" and job.preprocessed_path else job.stored_path)
    if not target.exists():
        raise HTTPException(status_code=404, detail="Stored document artifact is no longer available")
    media_type = "image/png" if kind == "preprocessed" else job.mime_type
    return FileResponse(path=target, media_type=media_type, filename=target.name)


@router.put("/{job_id}/rows/{row_id}", response_model=ImportRowOut)
def update_import_row(
    job_id: uuid.UUID,
    row_id: uuid.UUID,
    payload: ImportRowUpdate,
    ctx: CurrentUserContext = Depends(require_permissions("imports:verify")),
    db: Session = Depends(get_db),
) -> ImportRowOut:
    job = db.get(ImportJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")
    ensure_post_access(ctx, job.post_id)

    row = db.get(RosterImportRow, row_id)
    if not row or row.import_job_id != job.id:
        raise HTTPException(status_code=404, detail="Import row not found")

    if payload.section_type is not None:
        row.section_type = payload.section_type
    if "matched_location_id" in payload.model_fields_set:
        row.matched_location_id = payload.matched_location_id
    if "matched_shift_id" in payload.model_fields_set:
        row.matched_shift_id = payload.matched_shift_id
    if "matched_staff_id" in payload.model_fields_set:
        row.matched_staff_id = payload.matched_staff_id
    if payload.detected_category is not None:
        row.detected_category = payload.detected_category
    if payload.verified_notes is not None:
        row.verified_notes = payload.verified_notes

    if payload.is_verified is not None:
        if payload.is_verified and row.section_type == "assignment":
            if not (row.matched_location_id and row.matched_shift_id and row.matched_staff_id):
                raise HTTPException(
                    status_code=400,
                    detail="Assignment rows require verified location, shift, and staff before marking verified.",
                )
        row.is_verified = payload.is_verified
        if payload.is_verified:
            row.is_uncertain = False
            row.uncertain_fields = []

    if all(r.is_verified for r in job.rows) and job.rows:
        job.status = "verified"

    db.commit()
    db.refresh(row)
    return ImportRowOut(
        id=row.id,
        row_index=row.row_index,
        section_type=row.section_type,
        raw_line=row.raw_line,
        detected_location=row.detected_location,
        matched_location_id=row.matched_location_id,
        detected_shift=row.detected_shift,
        matched_shift_id=row.matched_shift_id,
        detected_rank=row.detected_rank,
        detected_staff_name=row.detected_staff_name,
        matched_staff_id=row.matched_staff_id,
        detected_category=row.detected_category,
        confidence_score=row.confidence_score,
        is_uncertain=row.is_uncertain,
        uncertain_fields=list(row.uncertain_fields or []),
        is_verified=row.is_verified,
        verified_notes=row.verified_notes,
    )


@router.post("/{job_id}/commit", response_model=ImportJobOut)
def commit_verified_import_to_draft(
    job_id: uuid.UUID,
    payload: ImportCommitRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require_permissions("imports:verify", "rosters:create")),
    db: Session = Depends(get_db),
) -> ImportJobOut:
    """Create a DRAFT roster exclusively from human-verified OCR assignment rows."""
    job = db.get(ImportJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")
    ensure_post_access(ctx, job.post_id)

    if job.status == "committed" and job.created_roster_id:
        raise HTTPException(status_code=409, detail="This import job has already been committed to a draft roster.")

    verified_assignments = [
        r for r in job.rows if r.is_verified and r.section_type == "assignment"
    ]
    if not verified_assignments:
        raise HTTPException(
            status_code=400,
            detail="Verify at least one assignment row before creating a draft roster.",
        )

    roster = db.scalar(
        select(Roster).where(Roster.post_id == job.post_id, Roster.roster_date == payload.roster_date)
    )
    if not roster:
        roster = Roster(
            post_id=job.post_id,
            roster_date=payload.roster_date,
            status="draft",
            version=1,
            notes=payload.notes or f"Created from verified OCR import ({job.original_filename})",
            created_by=ctx.id,
        )
        db.add(roster)
        db.flush()
    elif roster.status not in {"draft", "returned"}:
        raise HTTPException(
            status_code=409,
            detail=f"Roster for {payload.roster_date} is '{roster.status}' and cannot receive OCR draft imports.",
        )

    for row in verified_assignments:
        if not (row.matched_location_id and row.matched_shift_id and row.matched_staff_id):
            continue
        check = check_assignment_conflicts(
            db,
            roster=roster,
            duty_location_id=row.matched_location_id,
            shift_id=row.matched_shift_id,
            staff_id=row.matched_staff_id,
        )
        if check.has_conflicts:
            raise HTTPException(
                status_code=409,
                detail=f"Row #{row.row_index} conflict: {check.conflicts[0].message}",
            )
        db.add(
            Assignment(
                roster_id=roster.id,
                post_id=roster.post_id,
                roster_date=roster.roster_date,
                duty_location_id=row.matched_location_id,
                shift_id=row.matched_shift_id,
                staff_id=row.matched_staff_id,
                notes=row.verified_notes,
                source_type="ocr_verified",
                created_by=ctx.id,
                updated_by=ctx.id,
            )
        )
        db.flush()

    job.status = "committed"
    job.created_roster_id = roster.id
    record_audit_log(
        db,
        action="import.committed_draft_roster",
        entity_type="import_job",
        entity_id=job.id,
        user_id=ctx.id,
        post_id=job.post_id,
        metadata={"roster_id": str(roster.id), "roster_date": str(payload.roster_date)},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    db.refresh(job)
    return _serialize_job(job)
