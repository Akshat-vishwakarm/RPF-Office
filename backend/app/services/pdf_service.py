"""ReportLab PDF generator reproducing the official RPF Duty Deployment Register with Devanagari shaping."""

import html
from io import BytesIO
from pathlib import Path
from typing import List, Tuple

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from app.core.config import ROOT_DIR, get_settings
from app.core.translations import (
    normalize_lang,
    t,
    translate_beat_name,
    translate_particular,
    translate_weekday,
)
from app.models.register import DailySheet


_FONTS_REGISTERED = False
_REGULAR_FONT = "RpfSansRegular"
_BOLD_FONT = "RpfSansBold"


def _ensure_fonts_registered() -> Tuple[str, str]:
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return _REGULAR_FONT, _BOLD_FONT

    settings = get_settings()
    candidates = [
        Path(settings.PDF_FONT_PRIMARY),
        Path(r"C:\Windows\Fonts\Nirmala.ttc"),
    ]
    nirmala_path = next((p for p in candidates if p.exists()), None)

    if nirmala_path is not None and nirmala_path.suffix.lower() == ".ttc":
        pdfmetrics.registerFont(
            TTFont(_REGULAR_FONT, str(nirmala_path), subfontIndex=0, shapable=True)
        )
        try:
            pdfmetrics.registerFont(
                TTFont(_BOLD_FONT, str(nirmala_path), subfontIndex=1, shapable=True)
            )
        except Exception:
            pdfmetrics.registerFont(
                TTFont(_BOLD_FONT, str(nirmala_path), subfontIndex=0, shapable=True)
            )
    else:
        noto_reg = ROOT_DIR / "backend" / "assets" / "fonts" / "NotoSansDevanagari-Regular.ttf"
        noto_bold = ROOT_DIR / "backend" / "assets" / "fonts" / "NotoSansDevanagari-Bold.ttf"
        if noto_reg.exists():
            pdfmetrics.registerFont(TTFont(_REGULAR_FONT, str(noto_reg), shapable=True))
            pdfmetrics.registerFont(
                TTFont(_BOLD_FONT, str(noto_bold if noto_bold.exists() else noto_reg), shapable=True)
            )
        else:
            from reportlab.pdfbase.pdfmetrics import registerFontFamily

            _REGULAR = "Helvetica"
            _BOLD = "Helvetica-Bold"
            registerFontFamily("Helvetica")
            _FONTS_REGISTERED = True
            return _REGULAR, _BOLD

    pdfmetrics.registerFontFamily(
        "RpfSans",
        normal=_REGULAR_FONT,
        bold=_BOLD_FONT,
        italic=_REGULAR_FONT,
        boldItalic=_BOLD_FONT,
    )
    _FONTS_REGISTERED = True
    return _REGULAR_FONT, _BOLD_FONT


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    safe = html.escape(text or "").replace("\r\n", "\n").replace("\n", "<br/>")
    if not safe:
        safe = "&nbsp;"
    return Paragraph(safe, style)


def _localize_header_title(sheet: DailySheet, lang: str) -> str:
    norm = normalize_lang(lang)
    base_title = sheet.header_title
    if norm != "en" and base_title.upper().startswith("DUTY DEPLOYMENT OF RPF POST"):
        post_part = base_title[len("DUTY DEPLOYMENT OF RPF POST"):].strip()
        base_title = f"{t(norm, 'duty_deployment_prefix')} — {post_part}"
    dt_label = t(norm, "dt_label", "DT")
    date_str = sheet.duty_date.strftime("%d/%m/%Y")
    day_str = translate_weekday(norm, sheet.day_name)
    return f"{base_title}   {dt_label}-{date_str} ({day_str})"


def build_pdf_filename(sheet: DailySheet) -> str:
    post_code = (sheet.post.code if sheet.post else "POST").upper()
    date_str = sheet.duty_date.strftime("%d-%m-%Y")
    return f"RPF_DUTY_{post_code}_{date_str}.pdf"


def generate_sheet_pdf_bytes(sheet: DailySheet, lang: str = "en") -> bytes:
    """Render official A4 Landscape RPF Duty Deployment Register PDF with Devanagari shaping."""
    reg_font, bold_font = _ensure_fonts_registered()
    norm = normalize_lang(lang)

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=16,
        rightMargin=16,
        topMargin=14,
        bottomMargin=14,
        title=f"{sheet.post.code} Duty Deployment {sheet.duty_date}",
    )

    title_style = ParagraphStyle(
        "RpfTitle",
        fontName=bold_font,
        fontSize=10,
        leading=12,
        alignment=TA_CENTER,
        textColor=colors.black,
        shaping=True,
    )
    sub_title_style = ParagraphStyle(
        "RpfSubTitle",
        fontName=bold_font,
        fontSize=9,
        leading=11,
        alignment=TA_CENTER,
        textColor=colors.black,
        shaping=True,
    )
    hdr_center = ParagraphStyle(
        "RpfHdrCenter",
        fontName=bold_font,
        fontSize=7.2,
        leading=8.8,
        alignment=TA_CENTER,
        textColor=colors.black,
        shaping=True,
    )
    cell_left_bold = ParagraphStyle(
        "RpfCellLeftBold",
        fontName=bold_font,
        fontSize=6.8,
        leading=8.2,
        alignment=TA_LEFT,
        textColor=colors.black,
        shaping=True,
    )
    cell_left = ParagraphStyle(
        "RpfCellLeft",
        fontName=reg_font,
        fontSize=6.8,
        leading=8.2,
        alignment=TA_LEFT,
        textColor=colors.black,
        shaping=True,
    )
    cell_center = ParagraphStyle(
        "RpfCellCenter",
        fontName=reg_font,
        fontSize=6.8,
        leading=8.2,
        alignment=TA_CENTER,
        textColor=colors.black,
        shaping=True,
    )
    cell_center_bold = ParagraphStyle(
        "RpfCellCenterBold",
        fontName=bold_font,
        fontSize=6.8,
        leading=8.2,
        alignment=TA_CENTER,
        textColor=colors.black,
        shaping=True,
    )

    duty_entries = sorted(sheet.duty_entries, key=lambda x: x.row_order)
    rest_entries = sorted(sheet.rest_entries, key=lambda x: x.row_order)
    leave_entries = sorted(sheet.leave_entries, key=lambda x: x.row_order)
    sick_entries = sorted(sheet.sick_entries, key=lambda x: x.row_order)
    strength_entries = sorted(sheet.strength_entries, key=lambda x: x.row_order)

    non_outstation = [d for d in duty_entries if not d.is_outstation_list]
    outstation_duty = next((d for d in duty_entries if d.is_outstation_list), None)

    rest_slots = max(len(rest_entries), 9)
    leave_slots = max(len(leave_entries), 9)
    sick_slots = max(len(sick_entries), 4)

    right_rows: List[Tuple[str, Tuple[str, str, str, str]]] = []
    for idx in range(rest_slots):
        if idx < len(rest_entries):
            r = rest_entries[idx]
            right_rows.append(("data", (str(r.serial_no), r.employee_name, r.type_period, r.from_to)))
        else:
            right_rows.append(("data", (str(idx + 1), "", "", "")))

    right_rows.append(("section", (t(norm, "leave_heading", "LEAVE"), "", "", "")))
    right_rows.append(
        (
            "subhdr",
            (
                t(norm, "sn_dot", "S.N"),
                t(norm, "employee_name", "Employee Name"),
                t(norm, "type_period", "Type & Period"),
                t(norm, "from_to", "From-To"),
            ),
        )
    )
    for idx in range(leave_slots):
        if idx < len(leave_entries):
            lv = leave_entries[idx]
            right_rows.append(("data", (str(lv.serial_no), lv.employee_name, lv.type_period, lv.from_to)))
        else:
            right_rows.append(("data", (str(idx + 1), "", "", "")))

    right_rows.append(("section", (t(norm, "sick_overstay_heading", "SICK / OVERSTAY"), "", "", "")))
    right_rows.append(
        (
            "subhdr",
            (
                t(norm, "sn_dot", "S.N"),
                t(norm, "employee_name", "Employee Name"),
                t(norm, "status_period", "Status / Period"),
                t(norm, "from_to", "From-To"),
            ),
        )
    )
    for idx in range(sick_slots):
        if idx < len(sick_entries):
            sk = sick_entries[idx]
            right_rows.append(("data", (str(sk.serial_no), sk.employee_name, sk.status_period, sk.from_to)))
        else:
            right_rows.append(("data", (str(idx + 1), "", "", "")))

    outstation_lines: List[str] = []
    if outstation_duty:
        for item in outstation_duty.outstation_items or []:
            serial = str(item.get("serial", "")).strip()
            text = str(item.get("text", "")).strip()
            if serial or text:
                outstation_lines.append(f"{serial}. {text}" if serial else text)

    left_fixed_count = len(non_outstation)
    min_out_rows = max(5, len(outstation_lines))
    total_body_rows = max(len(right_rows), left_fixed_count + min_out_rows)

    night_hdr = sheet.night_shift_label
    if sheet.night_shift_date_label:
        night_hdr = f"{night_hdr}\n{sheet.night_shift_date_label}"

    rows: List[List[object]] = []
    style_cmds: List[tuple] = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]

    # Row 0: Main Header
    rows.append([_p(_localize_header_title(sheet, norm), title_style)] + [""] * 8)
    style_cmds.append(("SPAN", (0, 0), (8, 0)))

    # Row 1: Office Designation
    rows.append([_p(sheet.office_designation, sub_title_style)] + [""] * 8)
    style_cmds.append(("SPAN", (0, 1), (8, 1)))

    # Rows 2-3: Column Headers
    rows.append(
        [
            _p(t(norm, "beat_label", "BEAT"), hdr_center),
            "",
            _p(night_hdr, hdr_center),
            _p(sheet.morning_shift_label, hdr_center),
            _p(sheet.evening_shift_label, hdr_center),
            _p(t(norm, "rest_cr_gh", "Rest + CR + GH"), hdr_center),
            "",
            "",
            "",
        ]
    )
    rows.append(
        [
            _p(t(norm, "sn_short", "S/N"), hdr_center),
            _p(f"{t(norm, 'duty_beat_name')}\n{t(norm, 'sub_ord_officers')}", hdr_center),
            "",
            "",
            "",
            _p(t(norm, "sn_dot", "S.N"), hdr_center),
            _p(t(norm, "employee_name", "Employee Name"), hdr_center),
            _p(t(norm, "type_period", "Type & Period"), hdr_center),
            _p(t(norm, "from_to", "From-To"), hdr_center),
        ]
    )
    style_cmds.extend(
        [
            ("SPAN", (0, 2), (1, 2)),
            ("SPAN", (2, 2), (2, 3)),
            ("SPAN", (3, 2), (3, 3)),
            ("SPAN", (4, 2), (4, 3)),
            ("SPAN", (5, 2), (8, 2)),
            ("BACKGROUND", (0, 2), (8, 3), colors.HexColor("#F4F4F4")),
        ]
    )

    body_start_idx = len(rows)
    out_start_idx = body_start_idx + left_fixed_count
    body_end_idx = body_start_idx + total_body_rows - 1

    for idx in range(total_body_rows):
        row_idx = body_start_idx + idx
        left_cells: List[object] = ["", "", "", "", ""]
        if idx < left_fixed_count:
            d = non_outstation[idx]
            beat_text = translate_beat_name(norm, d.beat_name)
            if d.beat_subtext:
                beat_text = f"{beat_text}\n{d.beat_subtext}"
            left_cells[0] = _p(d.serial_label, cell_center_bold)
            left_cells[1] = _p(beat_text, cell_left_bold)
            if d.is_merged_shifts:
                left_cells[2] = _p(d.merged_text, cell_left)
                style_cmds.append(("SPAN", (2, row_idx), (4, row_idx)))
            else:
                left_cells[2] = _p(d.shift_1_text, cell_center)
                left_cells[3] = _p(d.shift_2_text, cell_center)
                left_cells[4] = _p(d.shift_3_text, cell_center)
        elif row_idx == out_start_idx:
            out_title = translate_beat_name(norm, outstation_duty.beat_name) if outstation_duty else t(
                norm, "beat.Out Stn & Others Duties", "Out Stn & Others Duties"
            )
            left_cells[0] = ""
            left_cells[1] = _p(out_title, cell_left_bold)
            left_cells[2] = _p("\n".join(outstation_lines), cell_left)

        right_cells: List[object] = ["", "", "", ""]
        if idx < len(right_rows):
            kind, rvals = right_rows[idx]
            if kind == "section":
                right_cells[0] = _p(rvals[0], hdr_center)
                style_cmds.append(("SPAN", (5, row_idx), (8, row_idx)))
                style_cmds.append(("BACKGROUND", (5, row_idx), (8, row_idx), colors.HexColor("#F4F4F4")))
            elif kind == "subhdr":
                right_cells = [_p(val, hdr_center) for val in rvals]
                style_cmds.append(("BACKGROUND", (5, row_idx), (8, row_idx), colors.HexColor("#F4F4F4")))
            else:
                right_cells[0] = _p(rvals[0], cell_center_bold)
                right_cells[1] = _p(rvals[1], cell_left)
                right_cells[2] = _p(rvals[2], cell_center)
                right_cells[3] = _p(rvals[3], cell_center)

        rows.append(left_cells + right_cells)

    if out_start_idx <= body_end_idx:
        style_cmds.append(("SPAN", (0, out_start_idx), (0, body_end_idx)))
        style_cmds.append(("SPAN", (1, out_start_idx), (1, body_end_idx)))
        style_cmds.append(("SPAN", (2, out_start_idx), (4, body_end_idx)))
        style_cmds.append(("VALIGN", (1, out_start_idx), (4, body_end_idx), "TOP"))

    # Spacer row
    spacer_idx = len(rows)
    rows.append([""] * 9)
    style_cmds.append(("SPAN", (0, spacer_idx), (8, spacer_idx)))

    # Bottom Section F: Staff Strength Summary
    shdr_idx = len(rows)
    rows.append(
        [
            _p(t(norm, "particulars", "Particulars"), hdr_center),
            "",
            _p(t(norm, "ipf", "IPF"), hdr_center),
            _p(t(norm, "si", "SI"), hdr_center),
            _p(t(norm, "asi", "ASI"), hdr_center),
            _p(t(norm, "hc", "HC"), hdr_center),
            _p(t(norm, "ct", "CT"), hdr_center),
            _p(t(norm, "total", "Total"), hdr_center),
            "",
        ]
    )
    style_cmds.append(("SPAN", (0, shdr_idx), (1, shdr_idx)))
    style_cmds.append(("BACKGROUND", (0, shdr_idx), (8, shdr_idx), colors.HexColor("#F4F4F4")))

    for st in strength_entries:
        r_idx = len(rows)
        is_key = st.particular_key in ("sanctioned", "present", "total_present")
        label_style = cell_left_bold if is_key else cell_left
        val_style = cell_center_bold if is_key else cell_center
        rows.append(
            [
                _p(translate_particular(norm, st.particular_key, st.particular_label), label_style),
                "",
                _p("" if st.ipf is None else str(st.ipf), val_style),
                _p("" if st.si is None else str(st.si), val_style),
                _p("" if st.asi is None else str(st.asi), val_style),
                _p("" if st.hc is None else str(st.hc), val_style),
                _p("" if st.ct is None else str(st.ct), val_style),
                _p("" if st.total is None else str(st.total), cell_center_bold),
                "",
            ]
        )
        style_cmds.append(("SPAN", (0, r_idx), (1, r_idx)))

    col_widths = [24, 148, 108, 108, 108, 27, 112, 84, 90]
    table = Table(rows, colWidths=col_widths, repeatRows=0)
    table.setStyle(TableStyle(style_cmds))

    doc.build([table])
    buffer.seek(0)
    return buffer.getvalue()
