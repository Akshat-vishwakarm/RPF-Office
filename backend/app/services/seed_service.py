"""Idempotent seeding for RBAC roles, permissions, synthetic posts, and demo users."""

from datetime import date
from typing import Dict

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
    StaffStrengthEntry,
)
from app.services.rbac_catalog import PERMISSIONS, ROLES
from app.services.sheet_template import (
    ADDITIONAL_DUTY_ROWS,
    DEFAULT_LEAVE_ROW_COUNT,
    DEFAULT_OUTSTATION_SLOTS,
    DEFAULT_REST_ROW_COUNT,
    DEFAULT_SICK_ROW_COUNT,
    MAIN_DUTY_ROWS,
    STRENGTH_ROWS,
    build_default_header_title,
    compute_day_name,
    default_night_shift_date_label,
)

DEMO_PASSWORD = "RpfDeskDemo@2026!"


def seed_rbac_and_demo_data(db: Session, *, include_demo_sheet: bool = True) -> Dict[str, int]:
    """Ensure baseline permissions, roles, synthetic posts, and synthetic users exist."""
    counts = {"permissions": 0, "roles": 0, "posts": 0, "users": 0, "sheets": 0}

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

    # 4. Synthetic Demo Users (never real employee identities)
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

    # 5. Optional Fictional Sample Sheet (yesterday / historical reference)
    if include_demo_sheet:
        bud_post = post_by_code["BUD"]
        demo_date = date(2026, 12, 21)
        existing_sheet = db.scalar(
            select(DailySheet).where(
                DailySheet.post_id == bud_post.id,
                DailySheet.duty_date == demo_date,
            )
        )
        if not existing_sheet:
            officer = user_by_username["officer_demo"]
            sheet = DailySheet(
                post_id=bud_post.id,
                duty_date=demo_date,
                day_name=compute_day_name(demo_date),
                header_title=build_default_header_title(bud_post.name),
                office_designation=bud_post.office_designation,
                night_shift_label="19:00 TO 07:00",
                night_shift_date_label=default_night_shift_date_label(demo_date),
                morning_shift_label="07:00 TO 15:00",
                evening_shift_label="15:00 TO 23:00",
                status="submitted",
                version=1,
                current_revision_no=0,
                reconciliation_warning=False,
                created_by=officer.id,
                submitted_by=officer.id,
            )

            sample_main = {
                0: ("ASI A. K. Joshi", "HC P. T. Pawar", "SI R. S. Sharma"),
                1: ("CT V. K. More", "L/CT S. A. Kulkarni", "L/CT N. D. Shinde"),
                2: ("CT D. M. Rao", "CT S. G. Kale", "CT M. R. Chavan"),
                3: ("HC B. N. Yadav", "CT H. P. Verma", "CT K. L. Tiwari"),
                4: ("CT R. V. Sawant", "HC G. S. Kadam", "CT P. D. Salve"),
                5: ("CT S. K. Dubey", "CT A. B. Nair", "CT N. M. Bhoir"),
                6: ("CT T. R. Gawde", "CT U. P. Bane", "CT J. S. Rane"),
                7: ("HC M. L. Solanki", "CT D. K. Gupta", "CT O. P. Chauhan"),
                8: ("CT C. P. Tripathi", "CT Y. N. Mishra", "CT B. S. Tomar"),
                9: ("CT L. R. Thakur", "CT V. S. Negi", "CT P. B. Rawat"),
                10: ("CT E. K. Mathew", "CT F. A. Shaikh", "CT Z. H. Khan"),
                11: ("ASI D. V. Lokhande + 1 CT", "HC S. R. Kamble + 1 CT", "SI K. M. Naik + 1 CT"),
            }

            row_order = 1
            for idx, row in enumerate(MAIN_DUTY_ROWS):
                s1, s2, s3 = sample_main.get(idx, ("", "", ""))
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
                    out_items = [
                        {"serial": "01", "text": "CT P. S. Thorat - CPDS(D) Team"},
                        {"serial": "02", "text": "HC R. B. Mane - DIG Security Aid"},
                        {"serial": "03", "text": "CT K. V. Gharat - Training Centre"},
                        {"serial": "04", "text": ""},
                        {"serial": "05", "text": ""},
                    ]
                else:
                    out_items = []

                beat_subtext = "05112/05210" if row["beat_name"] == "Local Divyang Coach T/E" else ""
                merged_val = ""
                if row["beat_name"] == "Local Divyang Coach T/E":
                    merged_val = "CT G. R. Salunkhe (07:00-15:00)"
                elif row["beat_name"] == "T/E DUTY":
                    merged_val = "Train Escort DN/UP Demo Special (CT A. S. Shetty)"

                s1_val = "ASI S. B. Mohite" if row["beat_name"] == "ABH Out Post ULNR STN" else ""
                s2_val = "CT R. K. Mhatre" if row["beat_name"] == "Court" else ""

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

            sample_rest = {
                1: ("CT S. D. Wagh", "CR-01", "21/12/2026"),
                2: ("HC M. P. Shinde", "R-01", "21/12/2026"),
            }
            for i in range(1, DEFAULT_REST_ROW_COUNT + 1):
                name, tp, ft = sample_rest.get(i, ("", "", ""))
                sheet.rest_entries.append(
                    RestEntry(row_order=i, serial_no=i, employee_name=name, type_period=tp, from_to=ft)
                )

            sample_leave = {
                1: ("CT A. M. Bhosale", "CL-03", "20/12 - 22/12/2026"),
                2: ("HC R. T. Jagtap", "LAP-05", "18/12 - 22/12/2026"),
                3: ("CT N. B. Pawar", "CL-02", "21/12 - 22/12/2026"),
                4: ("CT V. G. Dighe", "LAP-07", "17/12 - 23/12/2026"),
                5: ("ASI K. R. Sathe", "CL-03", "20/12 - 22/12/2026"),
                6: ("CT H. S. Sonawane", "CL-02", "21/12 - 22/12/2026"),
                7: ("CT P. M. Shirke", "LAP-04", "19/12 - 22/12/2026"),
            }
            for i in range(1, DEFAULT_LEAVE_ROW_COUNT + 1):
                name, tp, ft = sample_leave.get(i, ("", "", ""))
                sheet.leave_entries.append(
                    LeaveEntry(row_order=i, serial_no=i, employee_name=name, type_period=tp, from_to=ft)
                )

            sample_sick = {
                1: ("CT D. S. Gaikwad", "Rly Hosp KYN / Sick", "19/12/2026 - Cont."),
            }
            for i in range(1, DEFAULT_SICK_ROW_COUNT + 1):
                name, sp, ft = sample_sick.get(i, ("", "", ""))
                sheet.sick_entries.append(
                    SickOverstayEntry(row_order=i, serial_no=i, employee_name=name, status_period=sp, from_to=ft)
                )

            sample_strength = {
                "sanctioned": (1, 1, 5, 13, 35, 55),
                "present": (1, 1, 4, 11, 26, 43),
                "rest_cr": (0, 0, 0, 0, 0, 0),
                "leave": (0, 0, 1, 1, 5, 7),
                "sick": (0, 0, 0, 0, 1, 1),
                "os_absent": (0, 0, 0, 0, 0, 0),
                "total_present": (1, 1, 3, 10, 20, 35),
            }
            for idx, srow in enumerate(STRENGTH_ROWS, start=1):
                vals = sample_strength[srow["key"]]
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
