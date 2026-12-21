"""Reporting endpoints supporting all 9 operational reports, PDF, and Excel exports in EN/HI/MR."""

import uuid
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUserContext, ensure_post_access, require_permissions
from app.core.database import get_db
from app.core.translations import t_report
from app.middleware.rate_limit import client_ip_from_request
from app.models import (
    Assignment,
    DutyLocation,
    ExternalDeployment,
    LeaveRecord,
    Post,
    Rank,
    Roster,
    Shift,
    Staff,
    User,
)
from app.services.audit_service import record_audit_log
from app.services.excel_service import generate_duty_chart_excel, generate_tabular_report_excel
from app.services.pdf_service import generate_official_duty_chart_pdf, generate_tabular_report_pdf

router = APIRouter(prefix="/reports", tags=["Reports"])

REPORT_TYPE_KEYS = {
    "daily_deployment": "daily_deployment_report",
    "monthly_deployment": "monthly_deployment_report",
    "employee_history": "employee_history_report",
    "leave_register": "leave_register_report",
    "rest_register": "rest_register_report",
    "sick_register": "sick_register_report",
    "outstation": "outstation_report",
    "strength": "strength_report",
    "shift_wise": "shift_report",
}


def _scope_posts(ctx: CurrentUserContext, post_id: Optional[uuid.UUID]) -> Optional[List[uuid.UUID]]:
    if post_id:
        ensure_post_access(ctx, post_id)
        return [post_id]
    if ctx.user.can_access_all_posts or "admin" in ctx.role_codes:
        return None
    return list(ctx.post_ids)


def _build_roster_export_context(db: Session, roster: Roster) -> Dict[str, Any]:
    post = db.get(Post, roster.post_id)
    locations = db.scalars(
        select(DutyLocation)
        .where(DutyLocation.post_id == roster.post_id, DutyLocation.is_active.is_(True))
        .order_by(DutyLocation.sort_order.asc(), DutyLocation.name.asc())
    ).all()
    shifts = db.scalars(
        select(Shift)
        .where(Shift.post_id == roster.post_id, Shift.is_active.is_(True))
        .order_by(Shift.sort_order.asc(), Shift.start_time.asc())
    ).all()

    matrix: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    deployed_staff_ids = set()
    for asn in roster.assignments:
        st = db.get(Staff, asn.staff_id)
        if st:
            deployed_staff_ids.add(st.id)
        matrix.setdefault((str(asn.duty_location_id), str(asn.shift_id)), []).append(
            {
                "staff_code": st.employee_code if st else "",
                "staff_name": st.full_name if st else "",
                "rank_code": st.rank.code if st and st.rank else "",
                "notes": asn.notes,
            }
        )

    abs_rows = db.scalars(
        select(LeaveRecord).where(
            LeaveRecord.post_id == roster.post_id,
            LeaveRecord.status == "approved",
            LeaveRecord.start_date <= roster.roster_date,
            LeaveRecord.end_date >= roster.roster_date,
        )
    ).all()

    rest_rows, leave_rows, sick_rows = [], [], []
    for lv in abs_rows:
        st = db.get(Staff, lv.staff_id)
        item = {
            "staff_code": st.employee_code if st else "",
            "staff_name": st.full_name if st else "",
            "rank_code": st.rank.code if st and st.rank else "",
            "category": lv.category,
            "start_date": str(lv.start_date),
            "end_date": str(lv.end_date),
            "reason": lv.reason,
        }
        if lv.category in {"R", "CR"}:
            rest_rows.append(item)
        elif lv.category in {"SICK", "OVERSTAY"}:
            sick_rows.append(item)
        else:
            leave_rows.append(item)

    ext_rows = db.scalars(
        select(ExternalDeployment).where(
            ExternalDeployment.post_id == roster.post_id,
            ExternalDeployment.status.in_(["scheduled", "active"]),
            ExternalDeployment.start_date <= roster.roster_date,
            ExternalDeployment.end_date >= roster.roster_date,
        )
    ).all()
    outstation_rows = []
    for ex in ext_rows:
        st = db.get(Staff, ex.staff_id)
        outstation_rows.append(
            {
                "staff_code": st.employee_code if st else "",
                "staff_name": st.full_name if st else "",
                "rank_code": st.rank.code if st and st.rank else "",
                "assignment_type": ex.assignment_type,
                "destination": ex.destination,
                "start_date": str(ex.start_date),
                "end_date": str(ex.end_date),
            }
        )

    active_staff_count = (
        db.scalar(
            select(func.count(Staff.id)).where(Staff.post_id == roster.post_id, Staff.status == "active")
        )
        or 0
    )
    prep_user = db.get(User, roster.submitted_by or roster.created_by)
    app_user = db.get(User, roster.published_by or roster.approved_by) if (roster.published_by or roster.approved_by) else None

    return {
        "post_name": post.name if post else "",
        "post_code": post.code if post else "",
        "roster_date_str": str(roster.roster_date),
        "roster_status": roster.status,
        "revision_no": roster.current_revision_no,
        "locations": [{"id": l.id, "name": l.name} for l in locations],
        "shifts": [
            {
                "id": s.id,
                "name": s.name,
                "start_time": s.start_time.strftime("%H:%M"),
                "end_time": s.end_time.strftime("%H:%M"),
            }
            for s in shifts
        ],
        "assignments_matrix": matrix,
        "rest_rows": rest_rows,
        "leave_rows": leave_rows,
        "sick_rows": sick_rows,
        "outstation_rows": outstation_rows,
        "strength_summary": {
            "sanctioned": post.sanctioned_strength if post else 0,
            "active": int(active_staff_count),
            "deployed": len(deployed_staff_ids),
            "rest": len(rest_rows),
            "leave": len(leave_rows),
            "sick_overstay": len(sick_rows),
            "outstation": len(outstation_rows),
        },
        "approval_info": {
            "prepared_by": prep_user.full_name if prep_user else "—",
            "approved_by": app_user.full_name if app_user else "Pending Approval",
        },
    }


def _query_tabular_report(
    db: Session,
    *,
    report_type: str,
    scoped_posts: Optional[List[uuid.UUID]],
    from_date: date,
    to_date: date,
    staff_id: Optional[uuid.UUID],
    lang: str,
) -> Tuple[str, List[str], List[List[Any]]]:
    if report_type not in REPORT_TYPE_KEYS:
        raise HTTPException(status_code=400, detail=f"Unsupported report_type '{report_type}'")

    is_viewer_only = False  # Enforced by caller if needed
    title_key = REPORT_TYPE_KEYS[report_type]

    def _post_filter(col):
        if scoped_posts is None:
            return True
        if not scoped_posts:
            return False
        return col.in_(scoped_posts)

    if report_type in {"daily_deployment", "monthly_deployment", "employee_history", "shift_wise"}:
        stmt = (
            select(Assignment, Roster, Post, DutyLocation, Shift, Staff, Rank)
            .join(Roster, Assignment.roster_id == Roster.id)
            .join(Post, Assignment.post_id == Post.id)
            .join(DutyLocation, Assignment.duty_location_id == DutyLocation.id)
            .join(Shift, Assignment.shift_id == Shift.id)
            .join(Staff, Assignment.staff_id == Staff.id)
            .join(Rank, Staff.rank_id == Rank.id)
            .where(_post_filter(Assignment.post_id))
            .where(Assignment.roster_date >= from_date, Assignment.roster_date <= to_date)
        )
        if staff_id:
            stmt = stmt.where(Assignment.staff_id == staff_id)
        if report_type == "shift_wise":
            stmt = stmt.order_by(Assignment.roster_date.desc(), Shift.sort_order.asc(), DutyLocation.sort_order.asc())
        else:
            stmt = stmt.order_by(Assignment.roster_date.desc(), Post.code.asc(), Shift.sort_order.asc())
        results = db.execute(stmt).all()
        headers = [
            t_report(lang, "date_label"),
            t_report(lang, "post_label"),
            t_report(lang, "shift"),
            t_report(lang, "location"),
            t_report(lang, "employee_id"),
            t_report(lang, "rank"),
            t_report(lang, "staff_name"),
            t_report(lang, "status_label"),
            t_report(lang, "remarks"),
        ]
        rows = [
            [
                str(asn.roster_date),
                post.code,
                f"{sh.name} ({sh.start_time.strftime('%H:%M')}-{sh.end_time.strftime('%H:%M')})",
                loc.name,
                st.employee_code,
                rk.code,
                st.full_name,
                t_report(lang, f"status_{ros.status}"),
                asn.notes or "—",
            ]
            for asn, ros, post, loc, sh, st, rk in results
        ]
        return title_key, headers, rows

    if report_type in {"leave_register", "rest_register", "sick_register"}:
        cats = {
            "leave_register": ["CL", "EL", "ML", "OTHER"],
            "rest_register": ["R", "CR"],
            "sick_register": ["SICK", "OVERSTAY"],
        }[report_type]
        stmt = (
            select(LeaveRecord, Post, Staff, Rank)
            .join(Post, LeaveRecord.post_id == Post.id)
            .join(Staff, LeaveRecord.staff_id == Staff.id)
            .join(Rank, Staff.rank_id == Rank.id)
            .where(_post_filter(LeaveRecord.post_id))
            .where(LeaveRecord.category.in_(cats))
            .where(LeaveRecord.end_date >= from_date, LeaveRecord.start_date <= to_date)
        )
        if staff_id:
            stmt = stmt.where(LeaveRecord.staff_id == staff_id)
        results = db.execute(stmt.order_by(LeaveRecord.start_date.desc())).all()
        headers = [
            t_report(lang, "post_label"),
            t_report(lang, "employee_id"),
            t_report(lang, "rank"),
            t_report(lang, "staff_name"),
            t_report(lang, "category"),
            t_report(lang, "from_date"),
            t_report(lang, "to_date"),
            t_report(lang, "status_label"),
            t_report(lang, "reason"),
        ]
        rows = [
            [
                post.code,
                st.employee_code,
                rk.code,
                st.full_name,
                lv.category,
                str(lv.start_date),
                str(lv.end_date),
                lv.status.title(),
                lv.reason or "—",
            ]
            for lv, post, st, rk in results
        ]
        return title_key, headers, rows

    if report_type == "outstation":
        stmt = (
            select(ExternalDeployment, Post, Staff, Rank)
            .join(Post, ExternalDeployment.post_id == Post.id)
            .join(Staff, ExternalDeployment.staff_id == Staff.id)
            .join(Rank, Staff.rank_id == Rank.id)
            .where(_post_filter(ExternalDeployment.post_id))
            .where(ExternalDeployment.end_date >= from_date, ExternalDeployment.start_date <= to_date)
        )
        if staff_id:
            stmt = stmt.where(ExternalDeployment.staff_id == staff_id)
        results = db.execute(stmt.order_by(ExternalDeployment.start_date.desc())).all()
        headers = [
            t_report(lang, "post_label"),
            t_report(lang, "employee_id"),
            t_report(lang, "rank"),
            t_report(lang, "staff_name"),
            t_report(lang, "category"),
            t_report(lang, "reason"),
            t_report(lang, "from_date"),
            t_report(lang, "to_date"),
            t_report(lang, "status_label"),
        ]
        rows = [
            [
                post.code,
                st.employee_code,
                rk.code,
                st.full_name,
                ex.assignment_type,
                ex.destination,
                str(ex.start_date),
                str(ex.end_date),
                ex.status.title(),
            ]
            for ex, post, st, rk in results
        ]
        return title_key, headers, rows

    # strength report
    posts = db.scalars(
        select(Post).where(_post_filter(Post.id)).order_by(Post.code.asc())
    ).all()
    headers = [
        t_report(lang, "post_label"),
        t_report(lang, "sanctioned_strength"),
        t_report(lang, "active_staff"),
        t_report(lang, "present_deployed"),
        t_report(lang, "on_rest"),
        t_report(lang, "on_leave"),
        t_report(lang, "sick_overstay"),
        t_report(lang, "outstation_count"),
    ]
    rows = []
    for p in posts:
        active_cnt = db.scalar(select(func.count(Staff.id)).where(Staff.post_id == p.id, Staff.status == "active")) or 0
        dep_cnt = db.scalar(
            select(func.count(func.distinct(Assignment.staff_id))).where(
                Assignment.post_id == p.id,
                Assignment.roster_date == to_date,
            )
        ) or 0
        rest_cnt = db.scalar(
            select(func.count(func.distinct(LeaveRecord.staff_id))).where(
                LeaveRecord.post_id == p.id,
                LeaveRecord.status == "approved",
                LeaveRecord.category.in_(["R", "CR"]),
                LeaveRecord.start_date <= to_date,
                LeaveRecord.end_date >= to_date,
            )
        ) or 0
        lv_cnt = db.scalar(
            select(func.count(func.distinct(LeaveRecord.staff_id))).where(
                LeaveRecord.post_id == p.id,
                LeaveRecord.status == "approved",
                LeaveRecord.category.in_(["CL", "EL", "ML", "OTHER"]),
                LeaveRecord.start_date <= to_date,
                LeaveRecord.end_date >= to_date,
            )
        ) or 0
        sick_cnt = db.scalar(
            select(func.count(func.distinct(LeaveRecord.staff_id))).where(
                LeaveRecord.post_id == p.id,
                LeaveRecord.status == "approved",
                LeaveRecord.category.in_(["SICK", "OVERSTAY"]),
                LeaveRecord.start_date <= to_date,
                LeaveRecord.end_date >= to_date,
            )
        ) or 0
        out_cnt = db.scalar(
            select(func.count(func.distinct(ExternalDeployment.staff_id))).where(
                ExternalDeployment.post_id == p.id,
                ExternalDeployment.status.in_(["scheduled", "active"]),
                ExternalDeployment.start_date <= to_date,
                ExternalDeployment.end_date >= to_date,
            )
        ) or 0
        rows.append([f"{p.code} — {p.name}", p.sanctioned_strength, active_cnt, dep_cnt, rest_cnt, lv_cnt, sick_cnt, out_cnt])

    return title_key, headers, rows


@router.get("/data")
def get_report_data(
    report_type: str = Query(...),
    post_id: Optional[uuid.UUID] = Query(default=None),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    staff_id: Optional[uuid.UUID] = Query(default=None),
    lang: str = Query(default="en", pattern="^(en|hi|mr)$"),
    ctx: CurrentUserContext = Depends(require_permissions("reports:view")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    scoped_posts = _scope_posts(ctx, post_id)
    end_d = to_date or date.today()
    start_d = from_date or (end_d - timedelta(days=30 if report_type == "monthly_deployment" else 0))

    title_key, headers, rows = _query_tabular_report(
        db,
        report_type=report_type,
        scoped_posts=scoped_posts,
        from_date=start_d,
        to_date=end_d,
        staff_id=staff_id,
        lang=lang,
    )
    return {
        "report_type": report_type,
        "title": t_report(lang, title_key),
        "from_date": str(start_d),
        "to_date": str(end_d),
        "headers": headers,
        "rows": rows,
        "total_rows": len(rows),
    }


@router.get("/roster/{roster_id}/pdf")
def export_roster_pdf(
    roster_id: uuid.UUID,
    request: Request,
    lang: str = Query(default="en", pattern="^(en|hi|mr)$"),
    ctx: CurrentUserContext = Depends(require_permissions("reports:export")),
    db: Session = Depends(get_db),
) -> Response:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)

    ctx_data = _build_roster_export_context(db, roster)
    pdf_bytes = generate_official_duty_chart_pdf(lang=lang, **ctx_data)

    record_audit_log(
        db,
        action="report.exported",
        entity_type="roster",
        entity_id=roster.id,
        user_id=ctx.id,
        post_id=roster.post_id,
        metadata={"format": "pdf", "lang": lang, "roster_date": str(roster.roster_date)},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    filename = f"RPF_Duty_Chart_{ctx_data['post_code']}_{roster.roster_date}_{lang}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/roster/{roster_id}/excel")
def export_roster_excel(
    roster_id: uuid.UUID,
    request: Request,
    lang: str = Query(default="en", pattern="^(en|hi|mr)$"),
    ctx: CurrentUserContext = Depends(require_permissions("reports:export")),
    db: Session = Depends(get_db),
) -> Response:
    roster = db.get(Roster, roster_id)
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found")
    ensure_post_access(ctx, roster.post_id)

    ctx_data = _build_roster_export_context(db, roster)
    ctx_data.pop("revision_no", None)
    ctx_data.pop("approval_info", None)
    xlsx_bytes = generate_duty_chart_excel(lang=lang, **ctx_data)

    record_audit_log(
        db,
        action="report.exported",
        entity_type="roster",
        entity_id=roster.id,
        user_id=ctx.id,
        post_id=roster.post_id,
        metadata={"format": "excel", "lang": lang, "roster_date": str(roster.roster_date)},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    filename = f"RPF_Duty_Chart_{ctx_data['post_code']}_{roster.roster_date}_{lang}.xlsx"
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/pdf")
def export_tabular_pdf(
    request: Request,
    report_type: str = Query(...),
    post_id: Optional[uuid.UUID] = Query(default=None),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    staff_id: Optional[uuid.UUID] = Query(default=None),
    lang: str = Query(default="en", pattern="^(en|hi|mr)$"),
    ctx: CurrentUserContext = Depends(require_permissions("reports:export")),
    db: Session = Depends(get_db),
) -> Response:
    scoped_posts = _scope_posts(ctx, post_id)
    end_d = to_date or date.today()
    start_d = from_date or (end_d - timedelta(days=30 if report_type == "monthly_deployment" else 0))

    title_key, headers, rows = _query_tabular_report(
        db,
        report_type=report_type,
        scoped_posts=scoped_posts,
        from_date=start_d,
        to_date=end_d,
        staff_id=staff_id,
        lang=lang,
    )
    subtitle = f"{t_report(lang, 'from_date')}: {start_d}  |  {t_report(lang, 'to_date')}: {end_d}"
    pdf_bytes = generate_tabular_report_pdf(
        lang=lang, title_key=title_key, subtitle=subtitle, headers=headers, rows=rows
    )
    record_audit_log(
        db,
        action="report.exported",
        entity_type="report",
        entity_id=report_type,
        user_id=ctx.id,
        post_id=post_id,
        metadata={"format": "pdf", "report_type": report_type, "lang": lang},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rpf_{report_type}_{lang}.pdf"'},
    )


@router.get("/export/excel")
def export_tabular_excel(
    request: Request,
    report_type: str = Query(...),
    post_id: Optional[uuid.UUID] = Query(default=None),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    staff_id: Optional[uuid.UUID] = Query(default=None),
    lang: str = Query(default="en", pattern="^(en|hi|mr)$"),
    ctx: CurrentUserContext = Depends(require_permissions("reports:export")),
    db: Session = Depends(get_db),
) -> Response:
    scoped_posts = _scope_posts(ctx, post_id)
    end_d = to_date or date.today()
    start_d = from_date or (end_d - timedelta(days=30 if report_type == "monthly_deployment" else 0))

    title_key, headers, rows = _query_tabular_report(
        db,
        report_type=report_type,
        scoped_posts=scoped_posts,
        from_date=start_d,
        to_date=end_d,
        staff_id=staff_id,
        lang=lang,
    )
    subtitle = f"{t_report(lang, 'from_date')}: {start_d}  |  {t_report(lang, 'to_date')}: {end_d}"
    xlsx_bytes = generate_tabular_report_excel(
        lang=lang, title_key=title_key, subtitle=subtitle, headers=headers, rows=rows
    )
    record_audit_log(
        db,
        action="report.exported",
        entity_type="report",
        entity_id=report_type,
        user_id=ctx.id,
        post_id=post_id,
        metadata={"format": "excel", "report_type": report_type, "lang": lang},
        ip_address=client_ip_from_request(request),
    )
    db.commit()
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="rpf_{report_type}_{lang}.xlsx"'},
    )
