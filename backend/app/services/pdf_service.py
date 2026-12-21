"""ReportLab PDF generator with HarfBuzz Devanagari shaping for English, Hindi, and Marathi."""

import os
import re
from datetime import datetime, timezone
from html import escape
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics, ttfonts
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import ROOT_DIR, get_settings
from app.core.translations import t_report

_FONTS_REGISTERED = False
_PRIMARY_FONT = "Nirmala"
_BOLD_FONT = "NirmalaB"
_SPLIT_DEVA_MODE = False


def _register_fonts() -> None:
    global _FONTS_REGISTERED, _PRIMARY_FONT, _BOLD_FONT, _SPLIT_DEVA_MODE
    if _FONTS_REGISTERED:
        return

    settings = get_settings()
    candidates = [
        settings.PDF_FONT_PRIMARY,
        r"C:\Windows\Fonts\Nirmala.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    ]
    nirmala_path = next((p for p in candidates if p and os.path.exists(p) and p.lower().endswith(".ttc")), None)

    if nirmala_path:
        pdfmetrics.registerFont(ttfonts.TTFont("RpfPrimary", nirmala_path, subfontIndex=0, shapable=True))
        pdfmetrics.registerFont(ttfonts.TTFont("RpfBold", nirmala_path, subfontIndex=1, shapable=True))
        pdfmetrics.registerFontFamily("RpfPrimary", normal="RpfPrimary", bold="RpfBold")
        _PRIMARY_FONT = "RpfPrimary"
        _BOLD_FONT = "RpfBold"
        _SPLIT_DEVA_MODE = False
    else:
        fonts_dir = ROOT_DIR / "backend" / "assets" / "fonts"
        latin_reg = fonts_dir / "NotoSans-Regular.ttf"
        latin_bold = fonts_dir / "NotoSans-Bold.ttf"
        deva_reg = fonts_dir / "NotoSansDevanagari-Regular.ttf"
        deva_bold = fonts_dir / "NotoSansDevanagari-Bold.ttf"
        if latin_reg.exists() and deva_reg.exists():
            pdfmetrics.registerFont(ttfonts.TTFont("RpfPrimary", str(latin_reg), shapable=True))
            pdfmetrics.registerFont(
                ttfonts.TTFont("RpfBold", str(latin_bold if latin_bold.exists() else latin_reg), shapable=True)
            )
            pdfmetrics.registerFont(ttfonts.TTFont("RpfDeva", str(deva_reg), shapable=True))
            pdfmetrics.registerFont(
                ttfonts.TTFont("RpfDevaBold", str(deva_bold if deva_bold.exists() else deva_reg), shapable=True)
            )
            _PRIMARY_FONT = "RpfPrimary"
            _BOLD_FONT = "RpfBold"
            _SPLIT_DEVA_MODE = True
        else:
            _PRIMARY_FONT = "Helvetica"
            _BOLD_FONT = "Helvetica-Bold"
            _SPLIT_DEVA_MODE = False

    _FONTS_REGISTERED = True


_DEVA_RUN_RE = re.compile(r"([\u0900-\u097F\u200C\u200D]+(?:\s+[\u0900-\u097F\u200C\u200D]+)*)")


def _format_markup(text: str, *, bold: bool = False) -> str:
    safe = escape(str(text or ""))
    if _SPLIT_DEVA_MODE:
        deva_font = "RpfDevaBold" if bold else "RpfDeva"
        safe = _DEVA_RUN_RE.sub(rf'<font name="{deva_font}">\1</font>', safe)
    if bold:
        return f"<b>{safe}</b>"
    return safe


def _p(text: str, style: ParagraphStyle, *, bold: bool = False) -> Paragraph:
    return Paragraph(_format_markup(text, bold=bold), style)


def _styles() -> Dict[str, ParagraphStyle]:
    _register_fonts()
    return {
        "title": ParagraphStyle(
            "RpfTitle",
            fontName=_BOLD_FONT,
            fontSize=13,
            leading=16,
            textColor=colors.white,
            shaping=True,
        ),
        "subtitle": ParagraphStyle(
            "RpfSubtitle",
            fontName=_PRIMARY_FONT,
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#E2E8F0"),
            shaping=True,
        ),
        "section": ParagraphStyle(
            "RpfSection",
            fontName=_BOLD_FONT,
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#0F2942"),
            spaceBefore=6,
            spaceAfter=3,
            shaping=True,
        ),
        "th": ParagraphStyle(
            "RpfTh",
            fontName=_BOLD_FONT,
            fontSize=8.5,
            leading=11,
            textColor=colors.white,
            shaping=True,
        ),
        "td": ParagraphStyle(
            "RpfTd",
            fontName=_PRIMARY_FONT,
            fontSize=8.2,
            leading=11,
            textColor=colors.HexColor("#0F172A"),
            shaping=True,
        ),
        "td_muted": ParagraphStyle(
            "RpfTdMuted",
            fontName=_PRIMARY_FONT,
            fontSize=8,
            leading=10.5,
            textColor=colors.HexColor("#64748B"),
            shaping=True,
        ),
    }


NAVY = colors.HexColor("#0F2942")
SLATE_HEADER = colors.HexColor("#1E3A5F")
ALT_ROW = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")
SUMMARY_BG = colors.HexColor("#EFF6FF")


def generate_official_duty_chart_pdf(
    *,
    lang: str,
    post_name: str,
    post_code: str,
    roster_date_str: str,
    roster_status: str,
    revision_no: int,
    locations: Sequence[Dict[str, Any]],
    shifts: Sequence[Dict[str, Any]],
    assignments_matrix: Dict[Tuple[str, str], List[Dict[str, Any]]],
    rest_rows: Sequence[Dict[str, Any]],
    leave_rows: Sequence[Dict[str, Any]],
    sick_rows: Sequence[Dict[str, Any]],
    outstation_rows: Sequence[Dict[str, Any]],
    strength_summary: Dict[str, int],
    approval_info: Dict[str, str],
) -> bytes:
    """Build an official A4 landscape RPF Daily Duty Deployment Chart PDF."""
    st = _styles()
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
        title=t_report(lang, "org_heading"),
    )

    elements: List[Any] = []
    status_label = t_report(lang, f"status_{roster_status}")
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # Banner
    banner_data = [
        [
            _p(t_report(lang, "org_heading"), st["title"]),
            _p(f"{t_report(lang, 'post_label')}: {post_code} — {post_name}", st["subtitle"]),
        ],
        [
            _p(
                f"{t_report(lang, 'date_label')}: {roster_date_str}   |   "
                f"{t_report(lang, 'status_label')}: {status_label}   |   "
                f"{t_report(lang, 'revision_label')}: #{revision_no}",
                st["subtitle"],
            ),
            _p(f"{t_report(lang, 'generated_at')}: {generated_at}", st["subtitle"]),
        ],
    ]
    banner = Table(banner_data, colWidths=[185 * mm, 88 * mm])
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(banner)
    elements.append(Spacer(1, 5))

    # Strength Summary Strip
    strength_headers = [
        _p(t_report(lang, "sanctioned_strength"), st["td"], bold=True),
        _p(t_report(lang, "active_staff"), st["td"], bold=True),
        _p(t_report(lang, "present_deployed"), st["td"], bold=True),
        _p(t_report(lang, "on_rest"), st["td"], bold=True),
        _p(t_report(lang, "on_leave"), st["td"], bold=True),
        _p(t_report(lang, "sick_overstay"), st["td"], bold=True),
        _p(t_report(lang, "outstation_count"), st["td"], bold=True),
    ]
    strength_vals = [
        _p(str(strength_summary.get("sanctioned", 0)), st["td"], bold=True),
        _p(str(strength_summary.get("active", 0)), st["td"], bold=True),
        _p(str(strength_summary.get("deployed", 0)), st["td"], bold=True),
        _p(str(strength_summary.get("rest", 0)), st["td"], bold=True),
        _p(str(strength_summary.get("leave", 0)), st["td"], bold=True),
        _p(str(strength_summary.get("sick_overstay", 0)), st["td"], bold=True),
        _p(str(strength_summary.get("outstation", 0)), st["td"], bold=True),
    ]
    s_table = Table([strength_headers, strength_vals], colWidths=[39 * mm] * 7)
    s_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SUMMARY_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(s_table)
    elements.append(Spacer(1, 6))

    # Main Duty Matrix Table
    shift_cols = list(shifts)
    loc_col_w = 56 * mm
    rem_col_w = 42 * mm
    avail_shift_w = 273 * mm - loc_col_w - rem_col_w
    per_shift_w = (avail_shift_w / max(1, len(shift_cols)))

    header_row = [_p(t_report(lang, "duty_location"), st["th"])]
    for sh in shift_cols:
        header_row.append(_p(f"{sh['name']} ({sh['start_time']}–{sh['end_time']})", st["th"]))
    header_row.append(_p(t_report(lang, "remarks"), st["th"]))

    matrix_rows: List[List[Any]] = [header_row]
    for loc in locations:
        row_cells: List[Any] = [_p(loc["name"], st["td"], bold=True)]
        row_notes: List[str] = []
        for sh in shift_cols:
            cell_asns = assignments_matrix.get((str(loc["id"]), str(sh["id"])), [])
            if not cell_asns:
                row_cells.append(_p(t_report(lang, "unassigned"), st["td_muted"]))
            else:
                lines = []
                for a in cell_asns:
                    lines.append(f"{a['rank_code']} {a['staff_name']} ({a['staff_code']})")
                    if a.get("notes"):
                        row_notes.append(a["notes"])
                row_cells.append(_p("\n".join(lines), st["td"]))
        row_cells.append(_p("; ".join(dict.fromkeys(row_notes)) if row_notes else "—", st["td_muted"]))
        matrix_rows.append(row_cells)

    col_widths = [loc_col_w] + [per_shift_w] * len(shift_cols) + [rem_col_w]
    duty_table = Table(matrix_rows, colWidths=col_widths, repeatRows=1)
    duty_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SLATE_HEADER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ALT_ROW]),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(duty_table)
    elements.append(Spacer(1, 6))

    def _add_sub_register(title_key: str, rows: Sequence[Dict[str, Any]], col_headers: List[str], extractor) -> None:
        elements.append(_p(t_report(lang, title_key), st["section"]))
        if not rows:
            elements.append(_p(t_report(lang, "none_recorded"), st["td_muted"]))
            return
        t_rows = [[_p(h, st["th"]) for h in col_headers]]
        for r in rows:
            t_rows.append([_p(str(val), st["td"]) for val in extractor(r)])
        w = 273 * mm / len(col_headers)
        sub_t = Table(t_rows, colWidths=[w] * len(col_headers), repeatRows=1)
        sub_t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SLATE_HEADER),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ALT_ROW]),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        elements.append(sub_t)

    _add_sub_register(
        "rest_section",
        rest_rows,
        [t_report(lang, "employee_id"), t_report(lang, "rank"), t_report(lang, "staff_name"), t_report(lang, "category"), t_report(lang, "from_date"), t_report(lang, "to_date")],
        lambda r: [r["staff_code"], r["rank_code"], r["staff_name"], r["category"], r["start_date"], r["end_date"]],
    )
    _add_sub_register(
        "leave_section",
        leave_rows,
        [t_report(lang, "employee_id"), t_report(lang, "rank"), t_report(lang, "staff_name"), t_report(lang, "category"), t_report(lang, "from_date"), t_report(lang, "to_date"), t_report(lang, "reason")],
        lambda r: [r["staff_code"], r["rank_code"], r["staff_name"], r["category"], r["start_date"], r["end_date"], r.get("reason") or "—"],
    )
    _add_sub_register(
        "sick_section",
        sick_rows,
        [t_report(lang, "employee_id"), t_report(lang, "rank"), t_report(lang, "staff_name"), t_report(lang, "category"), t_report(lang, "from_date"), t_report(lang, "to_date"), t_report(lang, "reason")],
        lambda r: [r["staff_code"], r["rank_code"], r["staff_name"], r["category"], r["start_date"], r["end_date"], r.get("reason") or "—"],
    )
    _add_sub_register(
        "outstation_section",
        outstation_rows,
        [t_report(lang, "employee_id"), t_report(lang, "rank"), t_report(lang, "staff_name"), t_report(lang, "category"), t_report(lang, "reason"), t_report(lang, "from_date"), t_report(lang, "to_date")],
        lambda r: [r["staff_code"], r["rank_code"], r["staff_name"], r["assignment_type"], r["destination"], r["start_date"], r["end_date"]],
    )

    elements.append(Spacer(1, 8))
    elements.append(_p(t_report(lang, "approval_section"), st["section"]))
    ap_table = Table(
        [
            [
                _p(f"{t_report(lang, 'prepared_by')}: {approval_info.get('prepared_by', '—')}", st["td"]),
                _p(f"{t_report(lang, 'approved_by')}: {approval_info.get('approved_by', '—')}", st["td"]),
            ]
        ],
        colWidths=[136.5 * mm, 136.5 * mm],
    )
    ap_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("BACKGROUND", (0, 0), (-1, -1), SUMMARY_BG),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(ap_table)

    doc.build(elements)
    return buf.getvalue()


def generate_tabular_report_pdf(
    *,
    lang: str,
    title_key: str,
    subtitle: str,
    headers: List[str],
    rows: List[List[Any]],
) -> bytes:
    """Generate a styled A4 landscape PDF for any tabular RPF administrative report."""
    st = _styles()
    buf = BytesIO()
    title = t_report(lang, title_key)
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
        title=title,
    )
    elements: List[Any] = []
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    banner = Table(
        [
            [_p(title, st["title"]), _p(f"{t_report(lang, 'generated_at')}: {generated_at}", st["subtitle"])],
            [_p(subtitle, st["subtitle"]), _p("", st["subtitle"])],
        ],
        colWidths=[195 * mm, 78 * mm],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(banner)
    elements.append(Spacer(1, 8))

    if not rows:
        elements.append(_p(t_report(lang, "none_recorded"), st["td_muted"]))
    else:
        table_data = [[_p(h, st["th"]) for h in headers]]
        for r in rows:
            table_data.append([_p(str(c if c is not None else "—"), st["td"]) for c in r])
        col_w = 273 * mm / max(1, len(headers))
        t = Table(table_data, colWidths=[col_w] * len(headers), repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SLATE_HEADER),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ALT_ROW]),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(t)

    doc.build(elements)
    return buf.getvalue()
