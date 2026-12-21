"""OpenCV preprocessing + Tesseract OCR duty chart digitization and verification service.

IMPORTANT: OCR extraction NEVER publishes a roster automatically and NEVER assumes
an uncertain match is correct. Uncertain fields are flagged for mandatory human review.
"""

import os
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import pypdfium2 as pdfium
import pytesseract
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import DutyLocation, ImportJob, Rank, RosterImportRow, Shift, Staff, SystemSetting

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "application/pdf"}


def _configure_tesseract() -> str:
    settings = get_settings()
    cmd = settings.TESSERACT_CMD.strip()
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    if settings.TESSDATA_PREFIX.strip():
        os.environ["TESSDATA_PREFIX"] = settings.TESSDATA_PREFIX.strip()
    return pytesseract.pytesseract.tesseract_cmd


def _resolve_ocr_languages(requested_langs: str) -> str:
    _configure_tesseract()
    try:
        installed = set(pytesseract.get_languages(config=""))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Tesseract OCR binary is unavailable or misconfigured: {exc}",
        ) from exc

    parts = [p.strip() for p in requested_langs.split("+") if p.strip()]
    valid = [p for p in parts if p in installed]
    if not valid:
        if "eng" in installed:
            valid = ["eng"]
        elif installed:
            valid = [sorted(installed)[0]]
        else:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No Tesseract language data packs are installed.",
            )
    return "+".join(valid)


def _preprocess_image(img_bgr: np.ndarray) -> np.ndarray:
    """Apply grayscale conversion, upscaling, denoising, CLAHE contrast boost, and deskewing."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    if w < 1600:
        scale = min(2.5, 1600.0 / max(1, w))
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    denoised = cv2.bilateralFilter(gray, d=7, sigmaColor=50, sigmaSpace=50)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)

    # Deskew using minimum area bounding box on dark text pixels
    thresh = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    coords = np.column_stack(np.where(thresh > 0))
    if len(coords) > 200:
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle
        if 0.5 < abs(angle) < 15.0:
            center = (enhanced.shape[1] // 2, enhanced.shape[0] // 2)
            rot_m = cv2.getRotationMatrix2D(center, angle, 1.0)
            enhanced = cv2.warpAffine(
                enhanced,
                rot_m,
                (enhanced.shape[1], enhanced.shape[0]),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REPLICATE,
            )

    return enhanced


def _load_image_from_bytes(data: bytes, ext: str) -> np.ndarray:
    if ext == ".pdf":
        pdf = pdfium.PdfDocument(data)
        if len(pdf) == 0:
            raise HTTPException(status_code=400, detail="Uploaded PDF contains no pages.")
        pil_img = pdf[0].render(scale=2.5).to_pil().convert("RGB")
        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Uploaded image could not be decoded.")
    return img


def _best_fuzzy_match(
    query: str,
    candidates: List[Tuple[uuid.UUID, str]],
    threshold: float = 0.62,
) -> Tuple[Optional[uuid.UUID], float]:
    q = re.sub(r"\s+", " ", query.strip().lower())
    if not q or not candidates:
        return None, 0.0
    best_id: Optional[uuid.UUID] = None
    best_score = 0.0
    for cid, label in candidates:
        c = label.strip().lower()
        if q == c or q in c or c in q:
            score = 0.96 if q == c else 0.88
        else:
            score = SequenceMatcher(None, q, c).ratio()
        if score > best_score:
            best_score = score
            best_id = cid
    if best_score < threshold:
        return None, best_score
    return best_id, best_score


def _detect_date(text: str) -> Optional[date]:
    patterns = [
        r"\b(\d{4})-(\d{2})-(\d{2})\b",
        r"\b(\d{2})/(\d{2})/(\d{4})\b",
        r"\b(\d{2})-(\d{2})-(\d{4})\b",
    ]
    for idx, pat in enumerate(patterns):
        m = re.search(pat, text)
        if m:
            try:
                if idx == 0:
                    return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            except ValueError:
                continue
    return None


def _parse_ocr_lines(
    db: Session,
    *,
    post_id: uuid.UUID,
    raw_text: str,
    avg_ocr_conf: float,
) -> List[Dict]:
    locations = db.scalars(
        select(DutyLocation).where(DutyLocation.post_id == post_id, DutyLocation.is_active.is_(True))
    ).all()
    shifts = db.scalars(
        select(Shift).where(Shift.post_id == post_id, Shift.is_active.is_(True))
    ).all()
    staff_rows = db.scalars(
        select(Staff).where(Staff.post_id == post_id, Staff.status == "active")
    ).all()
    ranks = db.scalars(select(Rank).where(Rank.is_active.is_(True))).all()

    loc_candidates = [(l.id, l.name) for l in locations]
    staff_candidates = [(s.id, f"{s.full_name} {s.employee_code}") for s in staff_rows]
    rank_codes = sorted([r.code for r in ranks], key=len, reverse=True)

    shift_keywords: Dict[str, Shift] = {}
    for sh in shifts:
        shift_keywords[sh.name.lower()] = sh
        shift_keywords[sh.code.lower()] = sh
    shift_aliases = {
        "night": "NIGHT",
        "रात्रि": "NIGHT",
        "रात्र": "NIGHT",
        "19:00": "NIGHT",
        "morning": "MORNING",
        "प्रातः": "MORNING",
        "सकाळ": "MORNING",
        "07:00": "MORNING",
        "evening": "EVENING",
        "सायं": "EVENING",
        "संध्याकाळ": "EVENING",
        "15:00": "EVENING",
    }

    current_section = "assignment"
    parsed_rows: List[Dict] = []

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if len(line) < 3:
            continue
        low = line.lower()

        if any(k in low for k in ["rest register", "rest / cr", "विश्राम", "विश्रांती"]):
            current_section = "rest"
            if len(line.split()) <= 4:
                continue
        elif any(k in low for k in ["leave register", "leave:", "अवकाश", "रजा"]):
            current_section = "leave"
            if len(line.split()) <= 4:
                continue
        elif any(k in low for k in ["sick", "overstay", "बीमार", "आजारी"]):
            current_section = "sick"
            if len(line.split()) <= 4:
                continue
        elif any(k in low for k in ["outstation", "special duty", "बाहरी", "बाह्य"]):
            current_section = "outstation"
            if len(line.split()) <= 4:
                continue

        # Skip pure header/banner lines
        if any(h in low for h in ["railway protection force", "duty deployment register", "duty location |"]):
            continue

        parts = [p.strip() for p in re.split(r"[|;\t]+|\s{3,}", line) if p.strip()]
        detected_loc: Optional[str] = None
        detected_shift: Optional[str] = None
        detected_rank: Optional[str] = None
        detected_staff: Optional[str] = None
        detected_cat: Optional[str] = None

        matched_loc_id: Optional[uuid.UUID] = None
        matched_shift_id: Optional[uuid.UUID] = None
        matched_staff_id: Optional[uuid.UUID] = None
        loc_score = 0.0
        staff_score = 0.0

        # Detect rank token
        for rc in rank_codes:
            if re.search(rf"\b{re.escape(rc)}\b", line, re.IGNORECASE):
                detected_rank = rc
                break

        # Detect shift token
        for alias, target_code in shift_aliases.items():
            if alias in low:
                detected_shift = alias
                for sh in shifts:
                    if sh.code.upper() == target_code or target_code.lower() in sh.name.lower():
                        matched_shift_id = sh.id
                        break
                if matched_shift_id:
                    break
        if not matched_shift_id:
            for sk, sh in shift_keywords.items():
                if sk in low:
                    detected_shift = sh.name
                    matched_shift_id = sh.id
                    break

        # Detect category for leave/rest/sick
        for cat in ["CR", "CL", "EL", "ML", "SICK", "OVERSTAY", "R"]:
            if re.search(rf"\b{cat}\b", line, re.IGNORECASE):
                detected_cat = cat
                break

        # Match location & staff against parts or full line
        if len(parts) >= 2:
            detected_loc = parts[0]
            matched_loc_id, loc_score = _best_fuzzy_match(parts[0], loc_candidates, threshold=0.55)
            staff_segment = parts[-1]
            for seg in parts[1:]:
                sid, sc = _best_fuzzy_match(seg, staff_candidates, threshold=0.52)
                if sc > staff_score:
                    staff_score = sc
                    matched_staff_id = sid
                    staff_segment = seg
            detected_staff = staff_segment
        else:
            # Single-line pattern e.g. "CCTV Control Room - Morning - HC Kiran Pawar"
            sub_parts = [p.strip() for p in re.split(r"\s*[-–:]\s*", line) if p.strip()]
            for sp in sub_parts:
                lid, lsc = _best_fuzzy_match(sp, loc_candidates, threshold=0.58)
                if lsc > loc_score:
                    loc_score = lsc
                    matched_loc_id = lid
                    detected_loc = sp
                sid, ssc = _best_fuzzy_match(sp, staff_candidates, threshold=0.55)
                if ssc > staff_score:
                    staff_score = ssc
                    matched_staff_id = sid
                    detected_staff = sp
            if not detected_staff:
                detected_staff = sub_parts[-1] if sub_parts else line

        # Confidence & uncertainty flags
        uncertain_fields: List[str] = []
        if avg_ocr_conf < 72.0:
            uncertain_fields.append("low_ocr_confidence")
        if current_section == "assignment":
            if not matched_loc_id or loc_score < 0.80:
                uncertain_fields.append("location")
            if not matched_shift_id:
                uncertain_fields.append("shift")
        if not matched_staff_id or staff_score < 0.82:
            uncertain_fields.append("staff")

        row_conf = round(max(0.0, min(100.0, (avg_ocr_conf * 0.5) + (staff_score * 30.0) + (loc_score * 20.0))), 1)
        parsed_rows.append(
            {
                "row_index": len(parsed_rows) + 1,
                "section_type": current_section,
                "raw_line": line,
                "detected_location": detected_loc,
                "matched_location_id": matched_loc_id,
                "detected_shift": detected_shift,
                "matched_shift_id": matched_shift_id,
                "detected_rank": detected_rank,
                "detected_staff_name": detected_staff,
                "matched_staff_id": matched_staff_id,
                "detected_category": detected_cat,
                "confidence_score": row_conf,
                "is_uncertain": bool(uncertain_fields),
                "uncertain_fields": uncertain_fields,
            }
        )

    return parsed_rows


async def process_uploaded_duty_chart(
    db: Session,
    *,
    post_id: uuid.UUID,
    user_id: uuid.UUID,
    upload_file: UploadFile,
    languages: str = "eng+hin+mar",
) -> ImportJob:
    """Validate upload, save restricted source file, preprocess with OpenCV, and run Tesseract OCR."""
    settings = get_settings()
    orig_name = Path(upload_file.filename or "upload.png").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed formats: JPG, JPEG, PNG, PDF.",
        )

    content_type = (upload_file.content_type or "").lower()
    if content_type and content_type not in ALLOWED_MIME_TYPES and content_type != "application/octet-stream":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported MIME type: {content_type}",
        )

    max_mb_setting = db.scalar(select(SystemSetting).where(SystemSetting.key == "max_upload_size_mb"))
    max_mb = int(max_mb_setting.value_json.get("mb", settings.MAX_UPLOAD_SIZE_MB)) if max_mb_setting else settings.MAX_UPLOAD_SIZE_MB
    retention_setting = db.scalar(select(SystemSetting).where(SystemSetting.key == "ocr_retention_days"))
    retention_days = int(retention_setting.value_json.get("days", settings.OCR_RETENTION_DAYS)) if retention_setting else settings.OCR_RETENTION_DAYS

    raw_bytes = await upload_file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > max_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_mb} MB.",
        )

    # Validate file signature before persisting
    img_bgr = _load_image_from_bytes(raw_bytes, ext)

    job_id = uuid.uuid4()
    job_dir = settings.upload_dir_path / str(post_id)
    job_dir.mkdir(parents=True, exist_ok=True)
    stored_path = job_dir / f"{job_id}_source{ext}"
    pre_path = job_dir / f"{job_id}_preprocessed.png"
    stored_path.write_bytes(raw_bytes)

    preprocessed = _preprocess_image(img_bgr)
    cv2.imwrite(str(pre_path), preprocessed)

    effective_langs = _resolve_ocr_languages(languages)
    ocr_data = pytesseract.image_to_data(
        preprocessed,
        lang=effective_langs,
        config="--psm 6",
        output_type=pytesseract.Output.DICT,
    )
    confs = [float(c) for c in ocr_data.get("conf", []) if str(c).lstrip("-").isdigit() and float(c) >= 0]
    avg_conf = round(sum(confs) / len(confs), 2) if confs else 0.0

    raw_text = pytesseract.image_to_string(
        preprocessed,
        lang=effective_langs,
        config="--psm 6",
    )

    detected_dt = _detect_date(raw_text)
    parsed_rows = _parse_ocr_lines(
        db,
        post_id=post_id,
        raw_text=raw_text,
        avg_ocr_conf=avg_conf,
    )

    job = ImportJob(
        id=job_id,
        post_id=post_id,
        uploaded_by=user_id,
        original_filename=orig_name,
        stored_path=str(stored_path),
        preprocessed_path=str(pre_path),
        mime_type=content_type or ("application/pdf" if ext == ".pdf" else "image/png"),
        file_size_bytes=len(raw_bytes),
        ocr_languages=effective_langs,
        status="processed",
        detected_date=detected_dt,
        raw_text=raw_text,
        confidence_avg=avg_conf,
        retention_expires_at=datetime.now(timezone.utc) + timedelta(days=retention_days),
    )
    db.add(job)
    db.flush()

    for r in parsed_rows:
        db.add(RosterImportRow(import_job_id=job.id, **r))

    db.commit()
    db.refresh(job)
    return job
