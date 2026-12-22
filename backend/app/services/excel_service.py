"""OpenPyXL Excel generator reproducing the official RPF Duty Deployment Register."""

import math
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.core.config import get_settings
from app.core.translations import (
    normalize_lang,
    t,
    translate_beat_name,
    translate_particular,
    translate_weekday,
)
from app.models.register import DailySheet


THIN_BLACK = Side(style="thin", color="000000")
CELL_BORDER = Border(left=THIN_BLACK, right=THIN_BLACK, top=THIN_BLACK, bottom=THIN_BLACK)

FONT_FAMILY = "Nirmala UI"
HEADER_FILL = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
SECTION_FILL = PatternFill(start_color="F5F5F5", end_color="F5F5F5", fill_type="solid")


def _estimate_line_count(text: str, col_chars: float) -> int:
    if not text:
        return 1
    lines = 0
    safe_width = max(int(col_chars), 6)
    for paragraph in text.splitlines() or [""]:
        lines += max(1, math.ceil(max(len(paragraph), 1) / safe_width))
    return max(1, lines)


def _format_cell(
    cell,
    *,
    bold: bool = False,
    size: int = 9,
    h_align: str = "center",
    v_align: str = "center",
    wrap: bool = True,
    fill: Optional[PatternFill] = None,
) -> None:
    cell.font = Font(name=FONT_FAMILY, size=size, bold=bold, color="000000")
    cell.alignment = Alignment(horizontal=h_align, vertical=v_align, wrap_text=wrap)
    cell.border = CELL_BORDER
    if fill is not None:
        cell.fill = fill


def _apply_border_range(ws, min_col: int, min_row: int, max_col: int, max_row: int) -> None:
    for r in range(min_row, max_row + 1):
        for c in range(min_col, max_col + 1):
            ws.cell(row=r, column=c).border = CELL_BORDER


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


def build_excel_filename(sheet: DailySheet) -> str:
    post_code = (sheet.post.code if sheet.post else "POST").upper()
    date_str = sheet.duty_date.strftime("%d-%m-%Y")
    return f"RPF_DUTY_{post_code}_{date_str}.xlsx"


def generate_sheet_excel(
    sheet: DailySheet,
    lang: str = "en",
    *,
    output_path: Optional[Path] = None,
    generator_hook: Optional[Callable[[DailySheet, Path], None]] = None,
) -> Tuple[Path, str]:
    """Generate formatted Excel workbook matching the original RPF paper register."""
    settings = get_settings()
    filename = build_excel_filename(sheet)
    target_path = output_path or (settings.excel_dir_path / filename)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    if generator_hook is not None:
        generator_hook(sheet, target_path)
        return target_path, filename

    norm = normalize_lang(lang)
    wb = Workbook()
    ws = wb.active
    ws.title = t(norm, "sheet_tab_name", "DAILY DUTY REGISTER")

    # Exact column widths aligned to A..I landscape paper register proportions
    col_widths = {
        1: 6.5,   # A: S/N
        2: 33.0,  # B: Duty Beat Name
        3: 20.0,  # C: 19:00 TO 07:00
        4: 20.0,  # D: 07:00 TO 15:00
        5: 20.0,  # E: 15:00 TO 23:00
        6: 7.5,   # F: Right S.N (and Strength HC column)
        7: 21.0,  # G: Employee Name (and Strength CT column)
        8: 15.0,  # H: Type & Period (and Strength Total column)
        9: 16.0,  # I: From-To
    }
    for col_idx, width in col_widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    # Row 1: Main Document Heading
    ws.merge_cells("A1:I1")
    ws["A1"] = _localize_header_title(sheet, norm)
    _apply_border_range(ws, 1, 1, 9, 1)
    _format_cell(ws["A1"], bold=True, size=12, h_align="center", v_align="center", fill=HEADER_FILL)
    ws.row_dimensions[1].height = 24

    # Row 2: Post / Office Designation
    ws.merge_cells("A2:I2")
    ws["A2"] = sheet.office_designation
    _apply_border_range(ws, 1, 2, 9, 2)
    _format_cell(ws["A2"], bold=True, size=11, h_align="center", v_align="center", fill=HEADER_FILL)
    ws.row_dimensions[2].height = 20

    # Rows 3-4: Column Headers (Left: BEAT/S/N/Beat Name/3 Shifts, Right: Rest + CR + GH)
    ws.merge_cells("A3:B3")
    ws["A3"] = t(norm, "beat_label", "BEAT")
    ws["A4"] = t(norm, "sn_short", "S/N")
    ws["B4"] = f"{t(norm, 'duty_beat_name')}\n{t(norm, 'sub_ord_officers')}"

    ws.merge_cells("C3:C4")
    night_label = sheet.night_shift_label
    if sheet.night_shift_date_label:
        night_label = f"{night_label}\n{sheet.night_shift_date_label}"
    ws["C3"] = night_label

    ws.merge_cells("D3:D4")
    ws["D3"] = sheet.morning_shift_label

    ws.merge_cells("E3:E4")
    ws["E3"] = sheet.evening_shift_label

    ws.merge_cells("F3:I3")
    ws["F3"] = t(norm, "rest_cr_gh", "Rest + CR + GH")
    ws["F4"] = t(norm, "sn_dot", "S.N")
    ws["G4"] = t(norm, "employee_name", "Employee Name")
    ws["H4"] = t(norm, "type_period", "Type & Period")
    ws["I4"] = t(norm, "from_to", "From-To")

    _apply_border_range(ws, 1, 3, 9, 4)
    for coord in ("A3", "A4", "C3", "D3", "E3", "F3", "F4", "G4", "H4", "I4"):
        _format_cell(ws[coord], bold=True, size=9, h_align="center", v_align="center", fill=SECTION_FILL)
    _format_cell(ws["B4"], bold=True, size=8, h_align="center", v_align="center", fill=SECTION_FILL)
    ws.row_dimensions[3].height = 17
    ws.row_dimensions[4].height = 24

    # Prepare ordered child lists
    duty_entries = sorted(sheet.duty_entries, key=lambda x: x.row_order)
    rest_entries = sorted(sheet.rest_entries, key=lambda x: x.row_order)
    leave_entries = sorted(sheet.leave_entries, key=lambda x: x.row_order)
    sick_entries = sorted(sheet.sick_entries, key=lambda x: x.row_order)

    non_outstation_duties = [d for d in duty_entries if not d.is_outstation_list]
    outstation_duty = next((d for d in duty_entries if d.is_outstation_list), None)

    rest_slots = max(len(rest_entries), 9)
    leave_slots = max(len(leave_entries), 9)
    sick_slots = max(len(sick_entries), 4)

    right_rows: List[Tuple[str, Tuple[str, str, str, str], bool]] = []
    for idx in range(rest_slots):
        if idx < len(rest_entries):
            r = rest_entries[idx]
            right_rows.append(("data", (str(r.serial_no), r.employee_name, r.type_period, r.from_to), False))
        else:
            right_rows.append(("data", (str(idx + 1), "", "", ""), False))

    right_rows.append(("section", (t(norm, "leave_heading", "LEAVE"), "", "", ""), True))
    right_rows.append(
        (
            "subhdr",
            (
                t(norm, "sn_dot", "S.N"),
                t(norm, "employee_name", "Employee Name"),
                t(norm, "type_period", "Type & Period"),
                t(norm, "from_to", "From-To"),
            ),
            True,
        )
    )
    for idx in range(leave_slots):
        if idx < len(leave_entries):
            lv = leave_entries[idx]
            right_rows.append(("data", (str(lv.serial_no), lv.employee_name, lv.type_period, lv.from_to), False))
        else:
            right_rows.append(("data", (str(idx + 1), "", "", ""), False))

    right_rows.append(("section", (t(norm, "sick_overstay_heading", "SICK / OVERSTAY"), "", "", ""), True))
    right_rows.append(
        (
            "subhdr",
            (
                t(norm, "sn_dot", "S.N"),
                t(norm, "employee_name", "Employee Name"),
                t(norm, "status_period", "Status / Period"),
                t(norm, "from_to", "From-To"),
            ),
            True,
        )
    )
    for idx in range(sick_slots):
        if idx < len(sick_entries):
            sk = sick_entries[idx]
            right_rows.append(("data", (str(sk.serial_no), sk.employee_name, sk.status_period, sk.from_to), False))
        else:
            right_rows.append(("data", (str(idx + 1), "", "", ""), False))

    outstation_lines: List[str] = []
    if outstation_duty:
        for item in outstation_duty.outstation_items or []:
            serial = str(item.get("serial", "")).strip()
            text = str(item.get("text", "")).strip()
            if serial or text:
                outstation_lines.append(f"{serial}. {text}" if serial else text)

    left_fixed_count = len(non_outstation_duties)
    min_outstation_rows = max(5, len(outstation_lines))
    total_body_rows = max(len(right_rows), left_fixed_count + min_outstation_rows)
    start_row = 5
    end_body_row = start_row + total_body_rows - 1

    # Write Left Block (non-outstation rows)
    row_min_heights = {r: 18.0 for r in range(start_row, end_body_row + 1)}

    for idx, d in enumerate(non_outstation_duties):
        r = start_row + idx
        beat_label = translate_beat_name(norm, d.beat_name)
        if d.beat_subtext:
            beat_label = f"{beat_label}\n{d.beat_subtext}"

        ws.cell(row=r, column=1, value=d.serial_label or "")
        ws.cell(row=r, column=2, value=beat_label)
        _format_cell(ws.cell(row=r, column=1), bold=True, size=9, h_align="center", v_align="center")
        _format_cell(ws.cell(row=r, column=2), bold=True, size=8.5, h_align="left", v_align="center")

        max_lines = _estimate_line_count(beat_label, col_widths[2] - 2)
        if d.is_merged_shifts:
            ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=5)
            ws.cell(row=r, column=3, value=d.merged_text or "")
            _apply_border_range(ws, 3, r, 5, r)
            _format_cell(ws.cell(row=r, column=3), bold=False, size=9, h_align="left", v_align="center")
            max_lines = max(max_lines, _estimate_line_count(d.merged_text or "", 54))
        else:
            vals = (d.shift_1_text or "", d.shift_2_text or "", d.shift_3_text or "")
            for offset, text_val in enumerate(vals):
                col = 3 + offset
                ws.cell(row=r, column=col, value=text_val)
                _format_cell(ws.cell(row=r, column=col), bold=False, size=8.5, h_align="center", v_align="center")
                max_lines = max(max_lines, _estimate_line_count(text_val, col_widths[col] - 2))

        row_min_heights[r] = max(row_min_heights[r], max_lines * 13.5 + 4)

    # Write Outstation merged tall area below fixed additional duties
    out_start = start_row + left_fixed_count
    if out_start <= end_body_row:
        ws.merge_cells(start_row=out_start, start_column=1, end_row=end_body_row, end_column=1)
        ws.merge_cells(start_row=out_start, start_column=2, end_row=end_body_row, end_column=2)
        ws.merge_cells(start_row=out_start, start_column=3, end_row=end_body_row, end_column=5)
        _apply_border_range(ws, 1, out_start, 5, end_body_row)

        out_title = translate_beat_name(norm, outstation_duty.beat_name) if outstation_duty else t(
            norm, "beat.Out Stn & Others Duties", "Out Stn & Others Duties"
        )
        ws.cell(row=out_start, column=1, value="")
        ws.cell(row=out_start, column=2, value=out_title)
        out_text = "\n".join(outstation_lines)
        ws.cell(row=out_start, column=3, value=out_text)

        _format_cell(ws.cell(row=out_start, column=1), bold=True, size=9, h_align="center", v_align="center")
        _format_cell(ws.cell(row=out_start, column=2), bold=True, size=9, h_align="left", v_align="top")
        _format_cell(ws.cell(row=out_start, column=3), bold=False, size=8.5, h_align="left", v_align="top")

        needed_out_height = _estimate_line_count(out_text, 54) * 13.5 + 10
        span_count = end_body_row - out_start + 1
        per_row_out_height = needed_out_height / span_count
        for rr in range(out_start, end_body_row + 1):
            row_min_heights[rr] = max(row_min_heights[rr], per_row_out_height)

    # Write Right Block (Rest + CR+GH, Leave, Sick/Overstay)
    for idx in range(total_body_rows):
        r = start_row + idx
        if idx < len(right_rows):
            kind, vals, is_bold = right_rows[idx]
            if kind == "section":
                ws.merge_cells(start_row=r, start_column=6, end_row=r, end_column=9)
                ws.cell(row=r, column=6, value=vals[0])
                _apply_border_range(ws, 6, r, 9, r)
                _format_cell(ws.cell(row=r, column=6), bold=True, size=9.5, h_align="center", v_align="center", fill=SECTION_FILL)
            elif kind == "subhdr":
                for c_off, val in enumerate(vals):
                    ws.cell(row=r, column=6 + c_off, value=val)
                    _format_cell(ws.cell(row=r, column=6 + c_off), bold=True, size=8.5, h_align="center", v_align="center", fill=SECTION_FILL)
            else:
                max_right_lines = 1
                for c_off, val in enumerate(vals):
                    col = 6 + c_off
                    ws.cell(row=r, column=col, value=val)
                    h_align = "center" if c_off in (0, 2, 3) else "left"
                    _format_cell(ws.cell(row=r, column=col), bold=(c_off == 0), size=8.5, h_align=h_align, v_align="center")
                    max_right_lines = max(max_right_lines, _estimate_line_count(val, col_widths[col] - 2))
                row_min_heights[r] = max(row_min_heights[r], max_right_lines * 13.5 + 4)
        else:
            for col in range(6, 10):
                ws.cell(row=r, column=col, value="")
                _format_cell(ws.cell(row=r, column=col), size=8.5)

    for r, height in row_min_heights.items():
        ws.row_dimensions[r].height = round(height, 1)

    # Thin Spacer Row above Staff Strength Summary
    spacer_row = end_body_row + 1
    _apply_border_range(ws, 1, spacer_row, 9, spacer_row)
    ws.row_dimensions[spacer_row].height = 10

    # Bottom Section F: Staff Strength Summary (A:B merged Particulars, C..H = IPF..Total, I blank)
    strength_header_row = spacer_row + 1
    ws.merge_cells(start_row=strength_header_row, start_column=1, end_row=strength_header_row, end_column=2)
    ws.cell(row=strength_header_row, column=1, value=t(norm, "particulars", "Particulars"))
    ws.cell(row=strength_header_row, column=3, value=t(norm, "ipf", "IPF"))
    ws.cell(row=strength_header_row, column=4, value=t(norm, "si", "SI"))
    ws.cell(row=strength_header_row, column=5, value=t(norm, "asi", "ASI"))
    ws.cell(row=strength_header_row, column=6, value=t(norm, "hc", "HC"))
    ws.cell(row=strength_header_row, column=7, value=t(norm, "ct", "CT"))
    ws.cell(row=strength_header_row, column=8, value=t(norm, "total", "Total"))
    ws.cell(row=strength_header_row, column=9, value="")
    _apply_border_range(ws, 1, strength_header_row, 9, strength_header_row)
    for col in (1, 3, 4, 5, 6, 7, 8, 9):
        _format_cell(
            ws.cell(row=strength_header_row, column=col),
            bold=True,
            size=9,
            h_align="left" if col == 1 else "center",
            v_align="center",
            fill=SECTION_FILL,
        )
    ws.row_dimensions[strength_header_row].height = 18

    strength_entries = sorted(sheet.strength_entries, key=lambda x: x.row_order)
    curr_row = strength_header_row + 1
    for st in strength_entries:
        is_total_row = st.particular_key in ("sanctioned", "present", "total_present")
        ws.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=2)
        ws.cell(
            row=curr_row,
            column=1,
            value=translate_particular(norm, st.particular_key, st.particular_label),
        )
        ws.cell(row=curr_row, column=3, value=st.ipf)
        ws.cell(row=curr_row, column=4, value=st.si)
        ws.cell(row=curr_row, column=5, value=st.asi)
        ws.cell(row=curr_row, column=6, value=st.hc)
        ws.cell(row=curr_row, column=7, value=st.ct)
        ws.cell(row=curr_row, column=8, value=st.total)
        ws.cell(row=curr_row, column=9, value="")
        _apply_border_range(ws, 1, curr_row, 9, curr_row)
        _format_cell(
            ws.cell(row=curr_row, column=1),
            bold=is_total_row,
            size=9,
            h_align="left",
            v_align="center",
        )
        for col in (3, 4, 5, 6, 7, 8, 9):
            _format_cell(
                ws.cell(row=curr_row, column=col),
                bold=is_total_row or col == 8,
                size=9,
                h_align="center",
                v_align="center",
            )
        ws.row_dimensions[curr_row].height = 17
        curr_row += 1

    last_row = max(curr_row - 1, strength_header_row)

    # Print & Page setup: Landscape A4 fit to 1 page wide x 1 page tall
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.page_margins.left = 0.25
    ws.page_margins.right = 0.25
    ws.page_margins.top = 0.35
    ws.page_margins.bottom = 0.35
    ws.page_margins.header = 0.15
    ws.page_margins.footer = 0.15
    ws.print_area = f"A1:I{last_row}"
    ws.oddHeader.center.text = t(norm, "generated_by", "RPF Desk Digital Register")
    ws.oddFooter.left.text = f"{sheet.post.code} | {sheet.duty_date.strftime('%d/%m/%Y')}"
    ws.oddFooter.right.text = f"{t(norm, 'page', 'Page')} &P / &N"

    wb.save(str(target_path))
    return target_path, filename
