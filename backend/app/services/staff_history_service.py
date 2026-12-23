"""Staff search and 7-day window duty history aggregation service."""

from datetime import date, timedelta
import re
from typing import List, Optional, Set
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.register import DailySheet, StaffMember
from app.schemas.staff import (
    DutyHistoryRecordOut,
    DutyHistorySummaryOut,
    StaffDutyHistoryOut,
    StaffSuggestionOut,
)


RANK_PREFIX_RE = re.compile(r"^(?:ipf|si|asi|l/ct|ct|hc)\b[\s.\-/:]*", re.IGNORECASE)


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def strip_rank_prefix(value: str) -> str:
    return normalize_text(RANK_PREFIX_RE.sub("", value.strip()))


def _is_midnight_crossing(label: str) -> bool:
    """Detect shifts whose start hour is greater than end hour (e.g., 19:00 TO 07:00)."""
    matches = re.findall(r"(\d{1,2})[:.]\d{2}", label or "")
    if len(matches) >= 2:
        try:
            start_hr = int(matches[0])
            end_hr = int(matches[1])
            return start_hr > end_hr
        except ValueError:
            return False
    return "19:00" in (label or "")


def _cell_matches_person(
    cell_text: str,
    normalized_name: str,
    *,
    employee_code: Optional[str] = None,
    rank: Optional[str] = None,
    disambiguate_rank: bool = False,
) -> bool:
    """Match an employee entry cell without conflating similar names like Pankaj Ram vs Pankaj Kumar."""
    raw = cell_text or ""
    norm_cell = normalize_text(raw)
    if not norm_cell:
        return False

    if employee_code:
        norm_code = normalize_text(employee_code)
        if re.search(rf"(?<![a-z0-9]){re.escape(norm_code)}(?![a-z0-9])", norm_cell):
            return True

    if not normalized_name:
        return False

    name_hit = bool(
        re.search(rf"(?<![a-z0-9]){re.escape(normalized_name)}(?![a-z0-9])", norm_cell)
    )
    if not name_hit:
        return False

    if disambiguate_rank and rank:
        norm_rank = normalize_text(rank)
        has_any_rank = bool(re.search(r"\b(ipf|si|asi|l/ct|ct|hc)\b", norm_cell))
        if has_any_rank:
            return bool(re.search(rf"\b{re.escape(norm_rank)}\b", norm_cell))

    return True


def search_staff_members(
    db: Session,
    *,
    query: str,
    post_ids: List[uuid.UUID],
    limit: int = 12,
) -> List[StaffSuggestionOut]:
    if not post_ids:
        return []

    raw_norm = normalize_text(query)
    stripped_norm = strip_rank_prefix(query)
    term = stripped_norm or raw_norm
    if not term:
        return []

    candidates = list(
        db.scalars(
            select(StaffMember)
            .where(
                StaffMember.post_id.in_(post_ids),
                StaffMember.is_active.is_(True),
                StaffMember.normalized_name.like(f"%{term}%")
                | func.lower(func.coalesce(StaffMember.employee_code, "")).like(f"%{term}%"),
            )
            .order_by(StaffMember.full_name.asc(), StaffMember.employee_code.asc())
            .limit(limit * 2)
        ).all()
    )

    def _sort_key(item: StaffMember) -> tuple:
        nm = item.normalized_name
        exact = 0 if nm == term else 1
        prefix = 0 if nm.startswith(term) else 1
        word_prefix = 0 if f" {term}" in f" {nm}" else 1
        return (exact, prefix, word_prefix, nm, item.employee_code or "")

    candidates.sort(key=_sort_key)
    return [StaffSuggestionOut.model_validate(c) for c in candidates[:limit]]


def _aggregate_history_rows(
    db: Session,
    *,
    post_ids: List[uuid.UUID],
    normalized_name: str,
    display_name: str,
    reference_date: date,
    days: int,
    employee_id: Optional[uuid.UUID] = None,
    employee_code: Optional[str] = None,
    rank: Optional[str] = None,
    is_demo_staff: bool = False,
    disambiguate_rank: bool = False,
) -> StaffDutyHistoryOut:
    window_end = reference_date - timedelta(days=1)
    window_start = reference_date - timedelta(days=days)

    sheets: List[DailySheet] = []
    if post_ids and window_end >= window_start:
        sheets = list(
            db.scalars(
                select(DailySheet)
                .options(
                    selectinload(DailySheet.duty_entries),
                    selectinload(DailySheet.rest_entries),
                    selectinload(DailySheet.leave_entries),
                    selectinload(DailySheet.sick_entries),
                )
                .where(
                    DailySheet.post_id.in_(post_ids),
                    DailySheet.duty_date >= window_start,
                    DailySheet.duty_date <= window_end,
                )
                .order_by(DailySheet.duty_date.desc())
            ).all()
        )

    records: List[DutyHistoryRecordOut] = []
    duty_dates: Set[date] = set()
    night_count = 0
    morning_count = 0
    evening_count = 0
    rest_dates: Set[date] = set()
    leave_dates: Set[date] = set()
    sick_dates: Set[date] = set()
    outstation_dates: Set[date] = set()
    any_demo = is_demo_staff

    for sheet in sheets:
        if sheet.is_demo_data:
            any_demo = True

        # 1. Section A & B Duty Entries
        for d in sorted(sheet.duty_entries, key=lambda x: x.row_order):
            if d.is_outstation_list:
                for item in d.outstation_items or []:
                    item_text = str(item.get("text", "")).strip()
                    if _cell_matches_person(
                        item_text,
                        normalized_name,
                        employee_code=employee_code,
                        rank=rank,
                        disambiguate_rank=disambiguate_rank,
                    ):
                        duty_dates.add(sheet.duty_date)
                        outstation_dates.add(sheet.duty_date)
                        records.append(
                            DutyHistoryRecordOut(
                                duty_date=sheet.duty_date,
                                day_name=sheet.day_name,
                                shift_category="outstation",
                                shift_label="Outstation",
                                duty_location=item_text or d.beat_name,
                                status_key="outstation",
                                detail_text=item_text,
                                crosses_midnight=False,
                            )
                        )
            elif d.is_merged_shifts:
                if _cell_matches_person(
                    d.merged_text,
                    normalized_name,
                    employee_code=employee_code,
                    rank=rank,
                    disambiguate_rank=disambiguate_rank,
                ):
                    duty_dates.add(sheet.duty_date)
                    records.append(
                        DutyHistoryRecordOut(
                            duty_date=sheet.duty_date,
                            day_name=sheet.day_name,
                            shift_category="special",
                            shift_label="Special",
                            duty_location=d.beat_name,
                            status_key="assigned",
                            detail_text=d.merged_text,
                            crosses_midnight=False,
                        )
                    )
            else:
                shift_cols = [
                    ("night", sheet.night_shift_label, d.shift_1_text, _is_midnight_crossing(sheet.night_shift_label)),
                    ("morning", sheet.morning_shift_label, d.shift_2_text, _is_midnight_crossing(sheet.morning_shift_label)),
                    ("evening", sheet.evening_shift_label, d.shift_3_text, _is_midnight_crossing(sheet.evening_shift_label)),
                ]
                for sh_cat, sh_label, cell_txt, crosses in shift_cols:
                    if _cell_matches_person(
                        cell_txt,
                        normalized_name,
                        employee_code=employee_code,
                        rank=rank,
                        disambiguate_rank=disambiguate_rank,
                    ):
                        duty_dates.add(sheet.duty_date)
                        if sh_cat == "night":
                            night_count += 1
                        elif sh_cat == "morning":
                            morning_count += 1
                        elif sh_cat == "evening":
                            evening_count += 1
                        records.append(
                            DutyHistoryRecordOut(
                                duty_date=sheet.duty_date,
                                day_name=sheet.day_name,
                                shift_category=sh_cat,
                                shift_label=sh_label,
                                duty_location=d.beat_name,
                                status_key="assigned",
                                detail_text=cell_txt,
                                crosses_midnight=crosses,
                            )
                        )

        # 2. Section C Rest + CR + GH
        for r in sheet.rest_entries:
            if _cell_matches_person(
                r.employee_name,
                normalized_name,
                employee_code=employee_code,
                rank=rank,
                disambiguate_rank=disambiguate_rank,
            ):
                rest_dates.add(sheet.duty_date)
                records.append(
                    DutyHistoryRecordOut(
                        duty_date=sheet.duty_date,
                        day_name=sheet.day_name,
                        shift_category="rest",
                        shift_label=r.type_period or "Rest",
                        duty_location="-",
                        status_key="rest",
                        detail_text=r.from_to or r.type_period,
                        crosses_midnight=False,
                    )
                )

        # 3. Section D Leave
        for lv in sheet.leave_entries:
            if _cell_matches_person(
                lv.employee_name,
                normalized_name,
                employee_code=employee_code,
                rank=rank,
                disambiguate_rank=disambiguate_rank,
            ):
                leave_dates.add(sheet.duty_date)
                records.append(
                    DutyHistoryRecordOut(
                        duty_date=sheet.duty_date,
                        day_name=sheet.day_name,
                        shift_category="leave",
                        shift_label=lv.type_period or "Leave",
                        duty_location="-",
                        status_key="leave",
                        detail_text=lv.from_to or lv.type_period,
                        crosses_midnight=False,
                    )
                )

        # 4. Section E Sick / Overstay
        for sk in sheet.sick_entries:
            if _cell_matches_person(
                sk.employee_name,
                normalized_name,
                employee_code=employee_code,
                rank=rank,
                disambiguate_rank=disambiguate_rank,
            ):
                sick_dates.add(sheet.duty_date)
                is_overstay = "overstay" in (sk.status_period or "").lower()
                records.append(
                    DutyHistoryRecordOut(
                        duty_date=sheet.duty_date,
                        day_name=sheet.day_name,
                        shift_category="sick",
                        shift_label=sk.status_period or "Sick",
                        duty_location="-",
                        status_key="overstay" if is_overstay else "sick",
                        detail_text=sk.from_to or sk.status_period,
                        crosses_midnight=False,
                    )
                )

    return StaffDutyHistoryOut(
        employee_id=employee_id,
        employee_code=employee_code,
        employee_name=display_name,
        rank=rank,
        reference_date=reference_date,
        window_start=window_start,
        window_end=window_end,
        days=days,
        has_history=len(records) > 0,
        is_demo_data=any_demo,
        summary=DutyHistorySummaryOut(
            total_duty_days=len(duty_dates),
            night_shifts=night_count,
            morning_shifts=morning_count,
            evening_shifts=evening_count,
            rest_days=len(rest_dates),
            leave_days=len(leave_dates),
            sick_days=len(sick_dates),
            outstation_days=len(outstation_dates),
        ),
        records=records,
    )


def get_duty_history_for_staff(
    db: Session,
    *,
    staff: StaffMember,
    reference_date: date,
    days: int = 7,
) -> StaffDutyHistoryOut:
    same_name_count = db.scalar(
        select(func.count(StaffMember.id)).where(
            StaffMember.post_id == staff.post_id,
            StaffMember.normalized_name == staff.normalized_name,
        )
    )
    return _aggregate_history_rows(
        db,
        post_ids=[staff.post_id],
        normalized_name=staff.normalized_name,
        display_name=staff.full_name,
        reference_date=reference_date,
        days=days,
        employee_id=staff.id,
        employee_code=staff.employee_code,
        rank=staff.rank,
        is_demo_staff=staff.is_demo_data,
        disambiguate_rank=(same_name_count or 0) > 1,
    )


def get_duty_history_by_name(
    db: Session,
    *,
    raw_name: str,
    post_ids: List[uuid.UUID],
    reference_date: date,
    days: int = 7,
) -> StaffDutyHistoryOut:
    clean = strip_rank_prefix(raw_name) or normalize_text(raw_name)
    if clean and post_ids:
        exact_matches = list(
            db.scalars(
                select(StaffMember).where(
                    StaffMember.post_id.in_(post_ids),
                    StaffMember.normalized_name == clean,
                    StaffMember.is_active.is_(True),
                )
            ).all()
        )
        if len(exact_matches) == 1:
            return get_duty_history_for_staff(
                db, staff=exact_matches[0], reference_date=reference_date, days=days
            )

    return _aggregate_history_rows(
        db,
        post_ids=post_ids,
        normalized_name=clean,
        display_name=raw_name.strip(),
        reference_date=reference_date,
        days=days,
    )
