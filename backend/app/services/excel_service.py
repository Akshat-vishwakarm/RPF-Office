"""OpenPyXL Excel export service with localized Unicode headers and clean formatting."""

from io import BytesIO
from typing import Any, Dict, List, Sequence, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.core.translations import t_report

_HEADER_FILL = PatternFill(start_color="0F2942", end_color="0F2942", fill_type="solid")
_SUBHEADER_FILL = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
_HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_TITLE_FONT = Font(name="Calibri", size=13, bold=True, color="0F2942")
_BODY_FONT = Font(name="Calibri", size=10)
_THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _auto_fit(ws) -> None:
    for col in ws.columns:
        max_len = 10
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = str(cell.value or "")
            for line in val.splitlines() or [""]:
                max_len = max(max_len, len(line) + 3)
        ws.column_dimensions[col_letter].width = min(max_len, 45)


def _style_table(ws, start_row: int, headers: List[str], rows: List[List[Any]]) -> None:
    for c_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=start_row, column=c_idx, value=h)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        cell.border = _THIN_BORDER

    for r_offset, row_vals in enumerate(rows, start=1):
        r_idx = start_row + r_offset
        for c_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val if val is not None else "—")
            cell.font = _BODY_FONT
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            cell.border = _THIN_BORDER


def generate_duty_chart_excel(
    *,
    lang: str,
    post_name: str,
    post_code: str,
    roster_date_str: str,
    roster_status: str,
    locations: Sequence[Dict[str, Any]],
    shifts: Sequence[Dict[str, Any]],
    assignments_matrix: Dict[Tuple[str, str], List[Dict[str, Any]]],
    rest_rows: Sequence[Dict[str, Any]],
    leave_rows: Sequence[Dict[str, Any]],
    sick_rows: Sequence[Dict[str, Any]],
    outstation_rows: Sequence[Dict[str, Any]],
    strength_summary: Dict[str, int],
) -> bytes:
    """Create a multi-sheet styled Excel workbook for a daily duty chart."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Duty Chart"

    ws["A1"] = t_report(lang, "org_heading")
    ws["A1"].font = _TITLE_FONT
    ws["A2"] = f"{t_report(lang, 'post_label')}: {post_code} — {post_name} | {t_report(lang, 'date_label')}: {roster_date_str} | {t_report(lang, 'status_label')}: {t_report(lang, f'status_{roster_status}')}"
    ws.freeze_panes = "A5"

    headers = [t_report(lang, "duty_location")]
    for sh in shifts:
        headers.append(f"{sh['name']} ({sh['start_time']}–{sh['end_time']})")
    headers.append(t_report(lang, "remarks"))

    matrix_rows: List[List[Any]] = []
    for loc in locations:
        row: List[Any] = [loc["name"]]
        notes: List[str] = []
        for sh in shifts:
            asns = assignments_matrix.get((str(loc["id"]), str(sh["id"])), [])
            if not asns:
                row.append(t_report(lang, "unassigned"))
            else:
                row.append("\n".join(f"{a['rank_code']} {a['staff_name']} ({a['staff_code']})" for a in asns))
                for a in asns:
                    if a.get("notes"):
                        notes.append(a["notes"])
        row.append("; ".join(dict.fromkeys(notes)) if notes else "—")
        matrix_rows.append(row)

    _style_table(ws, 4, headers, matrix_rows)
    _auto_fit(ws)

    # Sheet 2: Rest & Leave & Sick
    ws_abs = wb.create_sheet(title="Rest Leave Sick")
    ws_abs["A1"] = t_report(lang, "rest_section")
    ws_abs["A1"].font = _TITLE_FONT
    combined_abs = []
    for r in [*rest_rows, *leave_rows, *sick_rows]:
        combined_abs.append(
            [r["staff_code"], r["rank_code"], r["staff_name"], r["category"], r["start_date"], r["end_date"], r.get("reason") or "—"]
        )
    _style_table(
        ws_abs,
        3,
        [
            t_report(lang, "employee_id"),
            t_report(lang, "rank"),
            t_report(lang, "staff_name"),
            t_report(lang, "category"),
            t_report(lang, "from_date"),
            t_report(lang, "to_date"),
            t_report(lang, "reason"),
        ],
        combined_abs,
    )
    _auto_fit(ws_abs)

    # Sheet 3: Outstation & Strength
    ws_out = wb.create_sheet(title="Outstation & Strength")
    ws_out["A1"] = t_report(lang, "outstation_section")
    ws_out["A1"].font = _TITLE_FONT
    out_rows = [
        [r["staff_code"], r["rank_code"], r["staff_name"], r["assignment_type"], r["destination"], r["start_date"], r["end_date"]]
        for r in outstation_rows
    ]
    _style_table(
        ws_out,
        3,
        [
            t_report(lang, "employee_id"),
            t_report(lang, "rank"),
            t_report(lang, "staff_name"),
            t_report(lang, "category"),
            t_report(lang, "reason"),
            t_report(lang, "from_date"),
            t_report(lang, "to_date"),
        ],
        out_rows,
    )
    summary_start = len(out_rows) + 6
    ws_out.cell(row=summary_start, column=1, value=t_report(lang, "strength_summary")).font = _TITLE_FONT
    _style_table(
        ws_out,
        summary_start + 1,
        [
            t_report(lang, "sanctioned_strength"),
            t_report(lang, "active_staff"),
            t_report(lang, "present_deployed"),
            t_report(lang, "on_rest"),
            t_report(lang, "on_leave"),
            t_report(lang, "sick_overstay"),
            t_report(lang, "outstation_count"),
        ],
        [
            [
                strength_summary.get("sanctioned", 0),
                strength_summary.get("active", 0),
                strength_summary.get("deployed", 0),
                strength_summary.get("rest", 0),
                strength_summary.get("leave", 0),
                strength_summary.get("sick_overstay", 0),
                strength_summary.get("outstation", 0),
            ]
        ],
    )
    _auto_fit(ws_out)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def generate_tabular_report_excel(
    *,
    lang: str,
    title_key: str,
    subtitle: str,
    headers: List[str],
    rows: List[List[Any]],
) -> bytes:
    """Create a styled single-sheet Excel workbook for tabular administrative reports."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws["A1"] = t_report(lang, title_key)
    ws["A1"].font = _TITLE_FONT
    ws["A2"] = subtitle
    ws.freeze_panes = "A5"
    _style_table(ws, 4, headers, rows)
    _auto_fit(ws)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
