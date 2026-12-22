"""Canonical paper-register template definitions matching the reference duty deployment sheet."""

from datetime import date, timedelta
from typing import Any, Dict, List


MAIN_DUTY_ROWS: List[Dict[str, Any]] = [
    {"serial_label": "1", "beat_name": "Shift In-charge & Roznamcha"},
    {"serial_label": "2", "beat_name": "CCTV Control Room"},
    {"serial_label": "3", "beat_name": "Lock-up & Arrest Duty"},
    {"serial_label": "4", "beat_name": "BUD PF 3"},
    {"serial_label": "5", "beat_name": "BUD PF 1 & 2"},
    {"serial_label": "6", "beat_name": "BUD PRS & C&A"},
    {"serial_label": "7", "beat_name": "BUD Loop Line / FATKA POINT"},
    {"serial_label": "8", "beat_name": "VGI PFs KYN Side & Siding"},
    {"serial_label": "9", "beat_name": "VGI PFs KJT Side & Siding"},
    {"serial_label": "10", "beat_name": "SHELL Station"},
    {"serial_label": "11", "beat_name": "ABH-BUD Section"},
    {"serial_label": "12", "beat_name": "BUD-SHELU Section / BUD-ABH Sectional Duty"},
]

ADDITIONAL_DUTY_ROWS: List[Dict[str, Any]] = [
    {
        "serial_label": "",
        "beat_name": "ABH Out Post ULNR STN",
        "beat_subtext": "",
        "is_merged_shifts": False,
        "is_outstation_list": False,
    },
    {
        "serial_label": "",
        "beat_name": "Others-BB/etc/RA Raid",
        "beat_subtext": "",
        "is_merged_shifts": False,
        "is_outstation_list": False,
    },
    {
        "serial_label": "",
        "beat_name": "Estb/RSMS/Misc",
        "beat_subtext": "",
        "is_merged_shifts": False,
        "is_outstation_list": False,
    },
    {
        "serial_label": "",
        "beat_name": "Crime",
        "beat_subtext": "",
        "is_merged_shifts": False,
        "is_outstation_list": False,
    },
    {
        "serial_label": "",
        "beat_name": "UT/Misc",
        "beat_subtext": "",
        "is_merged_shifts": False,
        "is_outstation_list": False,
    },
    {
        "serial_label": "",
        "beat_name": "Court",
        "beat_subtext": "",
        "is_merged_shifts": False,
        "is_outstation_list": False,
    },
    {
        "serial_label": "",
        "beat_name": "T C CHECKING",
        "beat_subtext": "",
        "is_merged_shifts": False,
        "is_outstation_list": False,
    },
    {
        "serial_label": "",
        "beat_name": "Local Divyang Coach T/E",
        "beat_subtext": "",
        "is_merged_shifts": True,
        "is_outstation_list": False,
    },
    {
        "serial_label": "",
        "beat_name": "T/E DUTY",
        "beat_subtext": "",
        "is_merged_shifts": True,
        "is_outstation_list": False,
    },
    {
        "serial_label": "",
        "beat_name": "Out Stn & Others Duties",
        "beat_subtext": "",
        "is_merged_shifts": True,
        "is_outstation_list": True,
    },
]

STRENGTH_ROWS: List[Dict[str, str]] = [
    {"key": "sanctioned", "label": "Sanctioned"},
    {"key": "present", "label": "Present"},
    {"key": "rest_cr", "label": "R+CR"},
    {"key": "leave", "label": "Leave"},
    {"key": "sick", "label": "Sick"},
    {"key": "os_absent", "label": "OS/Absent"},
    {"key": "total_present", "label": "Total Present"},
]

DEFAULT_REST_ROW_COUNT = 9
DEFAULT_LEAVE_ROW_COUNT = 9
DEFAULT_SICK_ROW_COUNT = 4
DEFAULT_OUTSTATION_SLOTS = 5


def compute_day_name(duty_date: date) -> str:
    """Return uppercase weekday name (e.g., MONDAY)."""
    return duty_date.strftime("%A").upper()


def default_night_shift_date_label(duty_date: date) -> str:
    """Compute span date label matching paper chart format e.g. (21&22/12/2026)."""
    prev_day = duty_date - timedelta(days=1)
    if prev_day.month == duty_date.month and prev_day.year == duty_date.year:
        return f"({prev_day.day:02d}&{duty_date.strftime('%d/%m/%Y')})"
    return f"({prev_day.strftime('%d/%m')}&{duty_date.strftime('%d/%m/%Y')})"


def build_default_header_title(post_name: str) -> str:
    """Return default upper title matching the paper register header."""
    return f"DUTY DEPLOYMENT OF RPF POST {post_name.upper()}"
