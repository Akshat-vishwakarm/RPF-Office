"""Idempotent seeding for RBAC roles, permissions, synthetic posts, demo staff, and 10 historical charts."""

from datetime import date, timedelta
import re
from typing import Dict, List, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.auth import Permission, Role, User
from app.models.register import (
    DailySheet,
    DutyEntry,
    LeaveEntry,
    Post,
    RestEntry,
    SickOverstayEntry,
    StaffMember,
    StaffStrengthEntry,
)
from app.services.rbac_catalog import PERMISSIONS, ROLES
from app.services.sheet_template import (
    ADDITIONAL_DUTY_ROWS,
    DEFAULT_LEAVE_ROW_COUNT,
    DEFAULT_REST_ROW_COUNT,
    DEFAULT_SICK_ROW_COUNT,
    MAIN_DUTY_ROWS,
    STRENGTH_ROWS,
    compute_day_name,
    default_night_shift_date_label,
)

DEMO_PASSWORD = "RpfDeskDemo@2026!"


def normalize_person_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


DEMO_STAFF_SPECS = [
    {"employee_code": "DEMO-BUD-101", "full_name": "Pankaj Ram", "rank": "CT"},
    {"employee_code": "DEMO-BUD-102", "full_name": "Subh", "rank": "CT"},
    {"employee_code": "DEMO-BUD-103", "full_name": "Pankaj Kumar", "rank": "HC"},
    {"employee_code": "DEMO-BUD-104", "full_name": "Amit Kumar", "rank": "CT"},
    {"employee_code": "DEMO-BUD-105", "full_name": "Rahul Sharma", "rank": "CT"},
    {"employee_code": "DEMO-BUD-106", "full_name": "Suresh Patil", "rank": "HC"},
    {"employee_code": "DEMO-BUD-107", "full_name": "Vijay Singh", "rank": "ASI"},
    {"employee_code": "DEMO-BUD-108", "full_name": "Anil Kumar", "rank": "SI"},
    {"employee_code": "DEMO-BUD-109", "full_name": "Rajesh More", "rank": "CT"},
    {"employee_code": "DEMO-BUD-110", "full_name": "Sunil Yadav", "rank": "HC"},
    {"employee_code": "DEMO-BUD-111", "full_name": "Manoj Sharma", "rank": "ASI"},
    {"employee_code": "DEMO-BUD-112", "full_name": "Ramesh Pawar", "rank": "CT"},
    # Staff member intentionally having 0 assignments to verify empty history popup state
    {"employee_code": "DEMO-BUD-113", "full_name": "Vikas Nair", "rank": "CT"},
]


def _build_demo_chart_spec(day_offset: int) -> Dict[str, object]:
    """Generate distinct varied historical chart content for 10 dates: 2026-12-12 .. 2026-12-21."""
    chart_date = date(2026, 12, 12) + timedelta(days=day_offset)
    date_iso = chart_date.isoformat()

    # Exact explicit assignments per day for Pankaj Ram, Pankaj Kumar, and Subh
    pankaj_ram_by_date: Dict[str, Tuple[str, object]] = {
        "2026-12-21": ("duty", (1, "morning", "CT Pankaj Ram")),
        "2026-12-20": ("duty", (3, "evening", "CT Pankaj Ram")),
        "2026-12-19": ("duty", (4, "night", "CT Pankaj Ram")),
        "2026-12-18": ("rest", ("CT Pankaj Ram", "CR-01", "18/12/2026")),
        "2026-12-17": ("duty", (6, "morning", "CT Pankaj Ram")),
        "2026-12-16": ("duty", (1, "evening", "CT Pankaj Ram")),
        "2026-12-15": ("duty", (3, "night", "CT Pankaj Ram")),
        "2026-12-14": ("duty", (4, "morning", "CT Pankaj Ram")),
        "2026-12-13": ("leave", ("CT Pankaj Ram", "CL-01", "13/12/2026")),
        "2026-12-12": ("duty", (2, "evening", "CT Pankaj Ram")),
    }
    pankaj_kumar_by_date: Dict[str, Tuple[str, object]] = {
        "2026-12-21": ("duty", (0, "morning", "HC Pankaj Kumar")),
        "2026-12-20": ("leave", ("HC Pankaj Kumar", "CL-02", "19/12 - 20/12/2026")),
        "2026-12-19": ("leave", ("HC Pankaj Kumar", "CL-02", "19/12 - 20/12/2026")),
        "2026-12-18": ("duty", (5, "night", "HC Pankaj Kumar")),
        "2026-12-17": ("duty", (7, "evening", "HC Pankaj Kumar")),
        "2026-12-16": ("rest", ("HC Pankaj Kumar", "R-01", "16/12/2026")),
        "2026-12-15": ("outstation", "HC Pankaj Kumar - CPDS(D) Team"),
        "2026-12-14": ("duty", (0, "night", "HC Pankaj Kumar")),
        "2026-12-13": ("duty", (8, "morning", "HC Pankaj Kumar")),
        "2026-12-12": ("rest", ("HC Pankaj Kumar", "CR-01", "12/12/2026")),
    }
    subh_by_date: Dict[str, Tuple[str, object]] = {
        "2026-12-21": ("duty", (2, "night", "CT Subh")),
        "2026-12-20": ("duty", (9, "morning", "CT Subh")),
        "2026-12-19": ("rest", ("CT Subh", "R-01", "19/12/2026")),
        "2026-12-18": ("leave", ("CT Subh", "CL-01", "18/12/2026")),
        "2026-12-17": ("duty", (11, "evening", "CT Subh")),
        "2026-12-16": ("duty", (10, "morning", "CT Subh")),
        "2026-12-15": ("sick", ("CT Subh", "Rly Hosp KYN / Sick", "15/12/2026")),
        "2026-12-14": ("duty", (9, "night", "CT Subh")),
        "2026-12-13": ("duty", (3, "evening", "CT Subh")),
        "2026-12-12": ("duty", (1, "morning", "CT Subh")),
    }

    # Base rotating roster matrix for the remaining 9 demo staff so every beat & shift varies across dates
    main_grid: Dict[int, List[str]] = {i: ["", "", ""] for i in range(12)}
    rot_ct = [
        "CT Amit Kumar",
        "CT Rahul Sharma",
        "CT Rajesh More",
        "CT Ramesh Pawar",
    ]
    rot_hc = ["HC Suresh Patil", "HC Sunil Yadav"]
    rot_sup = ["ASI Vijay Singh", "SI Anil Kumar", "ASI Manoj Sharma"]

    shift_idx_map = {"night": 0, "morning": 1, "evening": 2}
    main_grid[0][day_offset % 3] = rot_sup[day_offset % 3]
    main_grid[0][(day_offset + 1) % 3] = rot_sup[(day_offset + 1) % 3]
    main_grid[0][(day_offset + 2) % 3] = rot_hc[day_offset % 2]

    main_grid[1][0] = rot_ct[day_offset % 4]
    main_grid[1][1] = rot_ct[(day_offset + 1) % 4]
    main_grid[1][2] = rot_ct[(day_offset + 2) % 4]

    main_grid[2][1] = rot_ct[(day_offset + 3) % 4]
    main_grid[2][2] = rot_hc[(day_offset + 1) % 2]

    main_grid[3][day_offset % 2] = rot_hc[day_offset % 2]
    main_grid[4][(day_offset + 1) % 3] = rot_ct[(day_offset + 1) % 4]
    main_grid[5][day_offset % 3] = rot_ct[(day_offset + 2) % 4]
    main_grid[6][(day_offset + 2) % 3] = rot_ct[(day_offset + 3) % 4]
    main_grid[7][0] = rot_hc[(day_offset + 1) % 2]
    main_grid[8][1] = rot_ct[day_offset % 4]
    main_grid[9][2] = rot_ct[(day_offset + 2) % 4]
    main_grid[10][day_offset % 3] = rot_ct[(day_offset + 3) % 4]
    main_grid[11][0] = f"{rot_sup[day_offset % 3]} + {rot_ct[day_offset % 4]}"
    main_grid[11][1] = f"{rot_sup[(day_offset + 1) % 3]} + {rot_ct[(day_offset + 1) % 4]}"

    rest_rows: List[Tuple[str, str, str]] = []
    leave_rows: List[Tuple[str, str, str]] = []
    sick_rows: List[Tuple[str, str, str]] = []
    outstation_items: List[Dict[str, str]] = []

    for spec in (pankaj_ram_by_date[date_iso], pankaj_kumar_by_date[date_iso], subh_by_date[date_iso]):
        kind, payload = spec
        if kind == "duty":
            beat_idx, sh_name, text_val = payload  # type: ignore[misc]
            s_idx = shift_idx_map[sh_name]
            existing = main_grid[beat_idx][s_idx]
            if existing and text_val not in existing:
                main_grid[beat_idx][s_idx] = text_val  # Place clearly in dedicated shift slot
            else:
                main_grid[beat_idx][s_idx] = text_val
        elif kind == "rest":
            rest_rows.append(payload)  # type: ignore[arg-type]
        elif kind == "leave":
            leave_rows.append(payload)  # type: ignore[arg-type]
        elif kind == "sick":
            sick_rows.append(payload)  # type: ignore[arg-type]
        elif kind == "outstation":
            outstation_items.append({"serial": f"{len(outstation_items) + 1:02d}", "text": str(payload)})

    # Add additional realistic varied rest, leave, sick, and outstation entries
    rest_rows.append((rot_ct[(day_offset + 2) % 4], "R-01", chart_date.strftime("%d/%m/%Y")))
    leave_rows.append((rot_ct[(day_offset + 3) % 4], "LAP-03", chart_date.strftime("%d/%m/%Y")))
    if day_offset % 2 == 0:
        sick_rows.append((rot_hc[(day_offset + 1) % 2], "Sick / Rly Hosp", chart_date.strftime("%d/%m/%Y")))
    else:
        sick_rows.append(("CT Rajesh More", "Overstay / Remarks awaited", chart_date.strftime("%d/%m/%Y")))

    outstation_items.append(
        {"serial": f"{len(outstation_items) + 1:02d}", "text": "CT Amit Kumar - DIG Security Aid (DEMO DATA)"}
    )
    outstation_items.append(
        {"serial": f"{len(outstation_items) + 1:02d}", "text": "CT Ramesh Pawar - Training Centre (DEMO DATA)"}
    )
    while len(outstation_items) < 5:
        outstation_items.append({"serial": f"{len(outstation_items) + 1:02d}", "text": ""})

    r_cnt = len(rest_rows)
    l_cnt = len(leave_rows)
    s_cnt = len(sick_rows)
    total_present_ct = max(0, 26 - r_cnt - l_cnt - s_cnt)
    strength = {
        "sanctioned": (1, 1, 5, 13, 35, 55),
        "present": (1, 1, 4, 11, 26, 43),
        "rest_cr": (0, 0, 0, 0, r_cnt, r_cnt),
        "leave": (0, 0, 0, 0, l_cnt, l_cnt),
        "sick": (0, 0, 0, 0, s_cnt, s_cnt),
        "os_absent": (0, 0, 0, 0, 0, 0),
        "total_present": (1, 1, 4, 11, total_present_ct, 43 - r_cnt - l_cnt - s_cnt),
    }

    return {
        "date": chart_date,
        "main_grid": main_grid,
        "rest_rows": rest_rows,
        "leave_rows": leave_rows,
        "sick_rows": sick_rows,
        "outstation_items": outstation_items,
        "strength": strength,
        "abh_post": rot_sup[(day_offset + 2) % 3],
        "court": rot_ct[day_offset % 4],
        "divyang": f"{rot_ct[(day_offset + 1) % 4]} (07:00-15:00)",
        "te_duty": f"Train Escort Special - {rot_hc[day_offset % 2]}",
    }


def seed_rbac_and_demo_data(db: Session, *, include_demo_sheet: bool = True) -> Dict[str, int]:
    """Ensure baseline permissions, roles, synthetic posts, users, demo staff, and 10 historical sheets."""
    counts = {"permissions": 0, "roles": 0, "posts": 0, "users": 0, "staff": 0, "sheets": 0}

    # 1. Permissions
    perm_by_code: Dict[str, Permission] = {
        p.code: p for p in db.scalars(select(Permission)).all()
    }
    for pdef in PERMISSIONS:
        if pdef.code not in perm_by_code:
            perm = Permission(code=pdef.code, module=pdef.module, description=pdef.description)
            db.add(perm)
            db.flush()
            perm_by_code[pdef.code] = perm
            counts["permissions"] += 1

    # 2. Roles
    role_by_code: Dict[str, Role] = {r.code: r for r in db.scalars(select(Role)).all()}
    for rdef in ROLES:
        role = role_by_code.get(rdef.code)
        if not role:
            role = Role(code=rdef.code, name=rdef.name, description=rdef.description)
            db.add(role)
            db.flush()
            role_by_code[rdef.code] = role
            counts["roles"] += 1
        target_perms = [perm_by_code[code] for code in rdef.permissions if code in perm_by_code]
        role.permissions = target_perms

    # 3. Synthetic RPF Posts
    post_specs = [
        {"code": "BUD", "name": "BADLAPUR", "office_designation": "IPF-BUD - HQ"},
        {"code": "VGI", "name": "VANGANI", "office_designation": "ASI-VGI - OP"},
    ]
    post_by_code: Dict[str, Post] = {p.code: p for p in db.scalars(select(Post)).all()}
    for spec in post_specs:
        if spec["code"] not in post_by_code:
            post = Post(
                code=spec["code"],
                name=spec["name"],
                office_designation=spec["office_designation"],
                is_active=True,
            )
            db.add(post)
            db.flush()
            post_by_code[spec["code"]] = post
            counts["posts"] += 1

    # 4. Synthetic Demo Users
    user_specs = [
        {
            "username": "admin_demo",
            "email": "admin_demo@rpf-desk.example.com",
            "full_name": "Demo System Administrator",
            "role_code": "admin",
            "can_access_all_posts": True,
            "post_codes": ["BUD", "VGI"],
        },
        {
            "username": "approver_demo",
            "email": "approver_demo@rpf-desk.example.com",
            "full_name": "I. K. Kulkarni (Demo IPF)",
            "role_code": "approver",
            "can_access_all_posts": False,
            "post_codes": ["BUD"],
        },
        {
            "username": "officer_demo",
            "email": "officer_demo@rpf-desk.example.com",
            "full_name": "S. P. Deshmukh (Demo Duty Officer)",
            "role_code": "duty_officer",
            "can_access_all_posts": False,
            "post_codes": ["BUD"],
        },
        {
            "username": "viewer_demo",
            "email": "viewer_demo@rpf-desk.example.com",
            "full_name": "R. N. Jadhav (Demo Viewer)",
            "role_code": "viewer",
            "can_access_all_posts": False,
            "post_codes": ["BUD"],
        },
        {
            "username": "vgi_officer_demo",
            "email": "vgi_officer_demo@rpf-desk.example.com",
            "full_name": "M. B. Patil (Demo VGI Officer)",
            "role_code": "duty_officer",
            "can_access_all_posts": False,
            "post_codes": ["VGI"],
        },
    ]

    user_by_username: Dict[str, User] = {u.username: u for u in db.scalars(select(User)).all()}
    for uspec in user_specs:
        if uspec["username"] not in user_by_username:
            user = User(
                username=uspec["username"],
                email=uspec["email"],
                full_name=uspec["full_name"],
                password_hash=hash_password(DEMO_PASSWORD),
                is_active=True,
                can_access_all_posts=uspec["can_access_all_posts"],
                preferred_language="en",
            )
            user.roles = [role_by_code[uspec["role_code"]]]
            user.assigned_posts = [post_by_code[code] for code in uspec["post_codes"]]
            db.add(user)
            db.flush()
            user_by_username[uspec["username"]] = user
            counts["users"] += 1

    # 5. Synthetic Demo Staff Directory (Post BUD)
    bud_post = post_by_code["BUD"]
    existing_staff_codes = {
        s.employee_code: s
        for s in db.scalars(select(StaffMember).where(StaffMember.post_id == bud_post.id)).all()
    }
    for sspec in DEMO_STAFF_SPECS:
        if sspec["employee_code"] not in existing_staff_codes:
            staff = StaffMember(
                post_id=bud_post.id,
                employee_code=sspec["employee_code"],
                full_name=sspec["full_name"],
                normalized_name=normalize_person_name(sspec["full_name"]),
                rank=sspec["rank"],
                is_active=True,
                is_demo_data=True,
            )
            db.add(staff)
            counts["staff"] += 1
    db.flush()

    # 6. 10 Synthetic Historical Duty Charts (2026-12-12 through 2026-12-21, marked DEMO DATA)
    if include_demo_sheet:
        officer = user_by_username["officer_demo"]
        for day_offset in range(10):
            spec = _build_demo_chart_spec(day_offset)
            demo_date: date = spec["date"]  # type: ignore[assignment]
            existing_sheet = db.scalar(
                select(DailySheet).where(
                    DailySheet.post_id == bud_post.id,
                    DailySheet.duty_date == demo_date,
                )
            )
            # Upgrade an earlier single non-DEMO 2026-12-21 placeholder if it lacks is_demo_data=True
            if existing_sheet and existing_sheet.is_demo_data:
                continue
            if existing_sheet and not existing_sheet.is_demo_data:
                db.delete(existing_sheet)
                db.flush()

            sheet = DailySheet(
                post_id=bud_post.id,
                duty_date=demo_date,
                day_name=compute_day_name(demo_date),
                header_title="DUTY DEPLOYMENT OF RPF POST BADLAPUR (DEMO DATA)",
                office_designation=f"{bud_post.office_designation} [DEMO DATA]",
                night_shift_label="19:00 TO 07:00",
                night_shift_date_label=default_night_shift_date_label(demo_date),
                morning_shift_label="07:00 TO 15:00",
                evening_shift_label="15:00 TO 23:00",
                status="submitted",
                version=1,
                current_revision_no=0,
                reconciliation_warning=False,
                is_demo_data=True,
                created_by=officer.id,
                submitted_by=officer.id,
            )

            main_grid: Dict[int, List[str]] = spec["main_grid"]  # type: ignore[assignment]
            row_order = 1
            for idx, row in enumerate(MAIN_DUTY_ROWS):
                s1, s2, s3 = main_grid[idx]
                sheet.duty_entries.append(
                    DutyEntry(
                        section="main",
                        row_order=row_order,
                        serial_label=row["serial_label"],
                        beat_name=row["beat_name"],
                        beat_subtext="",
                        is_merged_shifts=False,
                        is_outstation_list=False,
                        shift_1_text=s1,
                        shift_2_text=s2,
                        shift_3_text=s3,
                        merged_text="",
                        outstation_items=[],
                    )
                )
                row_order += 1

            for row in ADDITIONAL_DUTY_ROWS:
                if row["is_outstation_list"]:
                    out_items = spec["outstation_items"]  # type: ignore[assignment]
                else:
                    out_items = []

                beat_subtext = "05112/05210" if row["beat_name"] == "Local Divyang Coach T/E" else ""
                merged_val = ""
                if row["beat_name"] == "Local Divyang Coach T/E":
                    merged_val = str(spec["divyang"])
                elif row["beat_name"] == "T/E DUTY":
                    merged_val = str(spec["te_duty"])

                s1_val = str(spec["abh_post"]) if row["beat_name"] == "ABH Out Post ULNR STN" else ""
                s2_val = str(spec["court"]) if row["beat_name"] == "Court" else ""

                sheet.duty_entries.append(
                    DutyEntry(
                        section="additional",
                        row_order=row_order,
                        serial_label=row["serial_label"],
                        beat_name=row["beat_name"],
                        beat_subtext=beat_subtext,
                        is_merged_shifts=row["is_merged_shifts"],
                        is_outstation_list=row["is_outstation_list"],
                        shift_1_text=s1_val,
                        shift_2_text=s2_val,
                        shift_3_text="",
                        merged_text=merged_val,
                        outstation_items=out_items,
                    )
                )
                row_order += 1

            rest_rows: List[Tuple[str, str, str]] = spec["rest_rows"]  # type: ignore[assignment]
            for i in range(1, DEFAULT_REST_ROW_COUNT + 1):
                name, tp, ft = rest_rows[i - 1] if i - 1 < len(rest_rows) else ("", "", "")
                sheet.rest_entries.append(
                    RestEntry(row_order=i, serial_no=i, employee_name=name, type_period=tp, from_to=ft)
                )

            leave_rows: List[Tuple[str, str, str]] = spec["leave_rows"]  # type: ignore[assignment]
            for i in range(1, DEFAULT_LEAVE_ROW_COUNT + 1):
                name, tp, ft = leave_rows[i - 1] if i - 1 < len(leave_rows) else ("", "", "")
                sheet.leave_entries.append(
                    LeaveEntry(row_order=i, serial_no=i, employee_name=name, type_period=tp, from_to=ft)
                )

            sick_rows: List[Tuple[str, str, str]] = spec["sick_rows"]  # type: ignore[assignment]
            for i in range(1, DEFAULT_SICK_ROW_COUNT + 1):
                name, sp, ft = sick_rows[i - 1] if i - 1 < len(sick_rows) else ("", "", "")
                sheet.sick_entries.append(
                    SickOverstayEntry(row_order=i, serial_no=i, employee_name=name, status_period=sp, from_to=ft)
                )

            strength: Dict[str, Tuple[int, int, int, int, int, int]] = spec["strength"]  # type: ignore[assignment]
            for idx, srow in enumerate(STRENGTH_ROWS, start=1):
                vals = strength[srow["key"]]
                sheet.strength_entries.append(
                    StaffStrengthEntry(
                        row_order=idx,
                        particular_key=srow["key"],
                        particular_label=srow["label"],
                        ipf=vals[0],
                        si=vals[1],
                        asi=vals[2],
                        hc=vals[3],
                        ct=vals[4],
                        total=vals[5],
                    )
                )

            db.add(sheet)
            db.flush()
            counts["sheets"] += 1

    db.commit()
    return counts
