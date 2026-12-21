"""Idempotent synthetic demonstration database seeder.

NOTE: All personnel names, employee codes, posts, locations, and credentials seeded
by this module are strictly fictional demonstration data for development and testing.
"""

from datetime import date, time, timedelta
from typing import Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Assignment,
    DutyLocation,
    ExternalDeployment,
    LeaveRecord,
    Permission,
    Post,
    Rank,
    Role,
    RolePermission,
    Roster,
    RosterApproval,
    Shift,
    Staff,
    SystemSetting,
    User,
    UserPost,
    UserPreference,
    UserRole,
)
from app.services.rbac_catalog import PERMISSIONS, ROLE_DEFINITIONS

DEMO_USER_PASSWORD = "RpfDemo@2026!"

SYNTHETIC_RANKS = [
    ("IPF", "Inspector Protection Force", 1),
    ("SI", "Sub-Inspector", 2),
    ("ASI", "Assistant Sub-Inspector", 3),
    ("HC", "Head Constable", 4),
    ("CT", "Constable", 5),
]

SYNTHETIC_POSTS = [
    {
        "code": "BUD",
        "name": "Badlapur RPF Post (Demo)",
        "division": "Demo Suburban Division",
        "sanctioned_strength": 24,
        "address": "Demo Railway Yard Complex, Badlapur Sector",
    },
    {
        "code": "VGI",
        "name": "Vangani RPF Outpost (Demo)",
        "division": "Demo Suburban Division",
        "sanctioned_strength": 10,
        "address": "Demo Outpost Complex, Vangani Sector",
    },
]

SYNTHETIC_LOCATIONS_BUD = [
    ("BUD-ROZ", "Shift In-charge & Roznamcha", "Control desk and daily diary supervision", 1, 10),
    ("BUD-CCTV", "CCTV Control Room", "Station surveillance console monitoring", 1, 20),
    ("BUD-LOCK", "Lock-up & Arrest Duty", "Custody watch and arrest register duty", 1, 30),
    ("BUD-PF3", "BUD PF 3", "Platform 3 patrol and passenger safety", 1, 40),
    ("BUD-PF12", "BUD PF 1 & 2", "Platforms 1 & 2 concourse and FOB watch", 2, 50),
    ("BUD-PRS", "BUD PRS & C&A", "Reservation counter and circulating area", 1, 60),
    ("BUD-LOOP", "BUD Loop Line / Fatka Point", "Yard perimeter and anti-trespass point", 1, 70),
    ("BUD-SHELL", "Shell Station", "Outlying yard inspection point", 1, 80),
    ("BUD-ABH", "ABH–BUD Section", "Track patrol section A", 1, 90),
    ("BUD-SHL", "BUD–SHELU Section", "Track patrol section B", 1, 100),
]

SYNTHETIC_LOCATIONS_VGI = [
    ("VGI-KYN", "VGI PFs KYN Side & Siding", "Vangani north platform and siding watch", 1, 10),
    ("VGI-KJT", "VGI PFs KJT Side & Siding", "Vangani south platform and siding watch", 1, 20),
]

SYNTHETIC_SHIFTS = [
    ("NIGHT", "Night", time(19, 0), time(7, 0), True, 720, 8, 10),
    ("MORNING", "Morning", time(7, 0), time(15, 0), False, 480, 8, 20),
    ("EVENING", "Evening", time(15, 0), time(23, 0), False, 480, 8, 30),
]

# Strictly synthetic demonstration identities
SYNTHETIC_STAFF_BUD = [
    ("DEMO-BUD-001", "Vikram Kulkarni", "IPF", "9000010001"),
    ("DEMO-BUD-002", "Aarav Deshmukh", "SI", "9000010002"),
    ("DEMO-BUD-003", "Priya Joshi", "SI", "9000010003"),
    ("DEMO-BUD-004", "Suresh Patil", "ASI", "9000010004"),
    ("DEMO-BUD-005", "Rohan Shinde", "ASI", "9000010005"),
    ("DEMO-BUD-006", "Kiran Pawar", "HC", "9000010006"),
    ("DEMO-BUD-007", "Manoj More", "HC", "9000010007"),
    ("DEMO-BUD-008", "Deepak Jadhav", "HC", "9000010008"),
    ("DEMO-BUD-009", "Neha Sawant", "HC", "9000010009"),
    ("DEMO-BUD-010", "Sanjay Chavan", "CT", "9000010010"),
    ("DEMO-BUD-011", "Anil Gaikwad", "CT", "9000010011"),
    ("DEMO-BUD-012", "Pooja Kamble", "CT", "9000010012"),
    ("DEMO-BUD-013", "Rajesh Nikam", "CT", "9000010013"),
    ("DEMO-BUD-014", "Sunil Bhoir", "CT", "9000010014"),
    ("DEMO-BUD-015", "Kavita Salunkhe", "CT", "9000010015"),
    ("DEMO-BUD-016", "Mahesh Bhosale", "CT", "9000010016"),
    ("DEMO-BUD-017", "Prakash Thorat", "CT", "9000010017"),
    ("DEMO-BUD-018", "Ganesh Kale", "CT", "9000010018"),
]

SYNTHETIC_STAFF_VGI = [
    ("DEMO-VGI-001", "Sneha Mane", "ASI", "9000020001"),
    ("DEMO-VGI-002", "Vivek Rane", "HC", "9000020002"),
    ("DEMO-VGI-003", "Nitin Shirke", "CT", "9000020003"),
    ("DEMO-VGI-004", "Ashok Mahajan", "CT", "9000020004"),
    ("DEMO-VGI-005", "Snehal Kadam", "CT", "9000020005"),
    ("DEMO-VGI-006", "Sachin Londhe", "CT", "9000020006"),
]


def seed_rbac_and_settings(db: Session) -> Dict[str, Role]:
    """Ensure canonical permissions, roles, ranks, and default settings exist."""
    perm_map: Dict[str, Permission] = {}
    for code, module, desc in PERMISSIONS:
        perm = db.scalar(select(Permission).where(Permission.code == code))
        if not perm:
            perm = Permission(code=code, module=module, description=desc)
            db.add(perm)
            db.flush()
        perm_map[code] = perm

    role_map: Dict[str, Role] = {}
    for rcode, rdata in ROLE_DEFINITIONS.items():
        role = db.scalar(select(Role).where(Role.code == rcode))
        if not role:
            role = Role(
                code=rcode,
                name=str(rdata["name"]),
                description=str(rdata["description"]),
                is_system=True,
            )
            db.add(role)
            db.flush()
        existing_perm_ids = set(
            db.scalars(select(RolePermission.permission_id).where(RolePermission.role_id == role.id)).all()
        )
        for pcode in rdata["permissions"]:  # type: ignore[index]
            perm = perm_map[pcode]
            if perm.id not in existing_perm_ids:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))
        role_map[rcode] = role

    for code, name, order in SYNTHETIC_RANKS:
        if not db.scalar(select(Rank).where(Rank.code == code)):
            db.add(Rank(code=code, name=name, hierarchy_order=order, is_active=True))

    defaults = {
        "min_rest_hours_between_shifts": (
            {"hours": 8, "enforce_hard_block": True},
            "Minimum rest hours required between consecutive shifts for the same staff member.",
        ),
        "ocr_retention_days": (
            {"days": 30},
            "Retention period in days for uploaded paper duty chart source files.",
        ),
        "max_upload_size_mb": (
            {"mb": 10},
            "Maximum allowed file upload size in megabytes for OCR import.",
        ),
    }
    for key, (val, desc) in defaults.items():
        if not db.scalar(select(SystemSetting).where(SystemSetting.key == key)):
            db.add(SystemSetting(key=key, value_json=val, description=desc))

    db.flush()
    return role_map


def seed_demo_data(db: Session, *, include_sample_roster: bool = True) -> None:
    """Populate synthetic demonstration posts, locations, shifts, staff, users, and sample records."""
    role_map = seed_rbac_and_settings(db)

    post_map: Dict[str, Post] = {}
    for pdata in SYNTHETIC_POSTS:
        post = db.scalar(select(Post).where(Post.code == pdata["code"]))
        if not post:
            post = Post(**pdata, is_active=True)
            db.add(post)
            db.flush()
        post_map[post.code] = post

    rank_map = {r.code: r for r in db.scalars(select(Rank)).all()}

    def ensure_locations(post: Post, rows: List[tuple]) -> List[DutyLocation]:
        locs = []
        for code, name, desc, req_staff, sort_ord in rows:
            loc = db.scalar(
                select(DutyLocation).where(DutyLocation.post_id == post.id, DutyLocation.name == name)
            )
            if not loc:
                loc = DutyLocation(
                    post_id=post.id,
                    code=code,
                    name=name,
                    description=desc,
                    default_required_staff=req_staff,
                    sort_order=sort_ord,
                    is_active=True,
                )
                db.add(loc)
                db.flush()
            locs.append(loc)
        return locs

    bud_locs = ensure_locations(post_map["BUD"], SYNTHETIC_LOCATIONS_BUD)
    ensure_locations(post_map["VGI"], SYNTHETIC_LOCATIONS_VGI)

    shift_map_by_post: Dict[str, Dict[str, Shift]] = {}
    for pcode, post in post_map.items():
        shift_map_by_post[pcode] = {}
        for scode, sname, st, et, midnight, dur, rest_h, sord in SYNTHETIC_SHIFTS:
            sh = db.scalar(select(Shift).where(Shift.post_id == post.id, Shift.code == scode))
            if not sh:
                sh = Shift(
                    post_id=post.id,
                    code=scode,
                    name=sname,
                    start_time=st,
                    end_time=et,
                    crosses_midnight=midnight,
                    duration_minutes=dur,
                    min_rest_hours=rest_h,
                    sort_order=sord,
                    is_active=True,
                )
                db.add(sh)
                db.flush()
            shift_map_by_post[pcode][scode] = sh

    def ensure_staff(post: Post, rows: List[tuple]) -> List[Staff]:
        staff_list = []
        for emp_code, full_name, rank_code, phone in rows:
            st = db.scalar(select(Staff).where(Staff.employee_code == emp_code))
            if not st:
                st = Staff(
                    employee_code=emp_code,
                    full_name=full_name,
                    rank_id=rank_map[rank_code].id,
                    post_id=post.id,
                    status="active",
                    phone=phone,
                    email=f"{emp_code.lower()}@rpf-demo.example.com",
                    joining_date=date(2021, 6, 15),
                )
                db.add(st)
                db.flush()
            staff_list.append(st)
        return staff_list

    bud_staff = ensure_staff(post_map["BUD"], SYNTHETIC_STAFF_BUD)
    ensure_staff(post_map["VGI"], SYNTHETIC_STAFF_VGI)

    demo_users = [
        ("admin_demo", "admin.demo@rpf-demo.example.com", "Demo System Administrator", "admin", True, None, [post_map["BUD"], post_map["VGI"]]),
        ("ipf_demo", "ipf.demo@rpf-demo.example.com", "Vikram Kulkarni (Demo IPF)", "ipf", False, post_map["BUD"], [post_map["BUD"], post_map["VGI"]]),
        ("officer_demo", "officer.demo@rpf-demo.example.com", "Aarav Deshmukh (Demo Officer)", "duty_officer", False, post_map["BUD"], [post_map["BUD"]]),
        ("viewer_demo", "viewer.demo@rpf-demo.example.com", "Demo Duty Viewer", "viewer", False, post_map["BUD"], [post_map["BUD"]]),
    ]

    user_map: Dict[str, User] = {}
    pw_hash = hash_password(DEMO_USER_PASSWORD)
    for uname, email, fname, rcode, all_posts, primary_post, assigned_posts in demo_users:
        user = db.scalar(select(User).where(User.username == uname))
        if not user:
            user = User(
                username=uname,
                email=email,
                full_name=fname,
                password_hash=pw_hash,
                is_active=True,
                can_access_all_posts=all_posts,
                primary_post_id=primary_post.id if primary_post else None,
            )
            db.add(user)
            db.flush()
            db.add(UserRole(user_id=user.id, role_id=role_map[rcode].id))
            for ap in assigned_posts:
                db.add(UserPost(user_id=user.id, post_id=ap.id))
            db.add(
                UserPreference(
                    user_id=user.id,
                    language="en",
                    default_post_id=primary_post.id if primary_post else post_map["BUD"].id,
                )
            )
            db.flush()
        user_map[uname] = user

    if include_sample_roster:
        today = date.today()
        bud_post = post_map["BUD"]
        existing_roster = db.scalar(
            select(Roster).where(Roster.post_id == bud_post.id, Roster.roster_date == today)
        )
        if not existing_roster:
            officer = user_map["officer_demo"]
            ipf = user_map["ipf_demo"]
            roster = Roster(
                post_id=bud_post.id,
                roster_date=today,
                status="draft",
                version=1,
                notes="Synthetic demonstration daily duty deployment chart.",
                created_by=officer.id,
            )
            db.add(roster)
            db.flush()

            shifts_bud = shift_map_by_post["BUD"]
            sample_assignments = [
                (bud_locs[0], shifts_bud["MORNING"], bud_staff[1], "Shift desk supervision"),
                (bud_locs[1], shifts_bud["MORNING"], bud_staff[5], "Console duty"),
                (bud_locs[2], shifts_bud["MORNING"], bud_staff[9], "Lock-up guard"),
                (bud_locs[4], shifts_bud["MORNING"], bud_staff[10], "Main platform patrol"),
                (bud_locs[1], shifts_bud["EVENING"], bud_staff[6], "Evening surveillance"),
                (bud_locs[4], shifts_bud["EVENING"], bud_staff[11], "Evening platform patrol"),
                (bud_locs[0], shifts_bud["NIGHT"], bud_staff[3], "Night Roznamcha"),
                (bud_locs[3], shifts_bud["NIGHT"], bud_staff[12], "PF 3 night beat"),
            ]
            for loc, sh, st, note in sample_assignments:
                db.add(
                    Assignment(
                        roster_id=roster.id,
                        post_id=bud_post.id,
                        roster_date=today,
                        duty_location_id=loc.id,
                        shift_id=sh.id,
                        staff_id=st.id,
                        notes=note,
                        source_type="manual",
                        created_by=officer.id,
                    )
                )

            # Yesterday published demo roster for immediate report & viewer verification
            yesterday = today - timedelta(days=1)
            if not db.scalar(select(Roster).where(Roster.post_id == bud_post.id, Roster.roster_date == yesterday)):
                y_roster = Roster(
                    post_id=bud_post.id,
                    roster_date=yesterday,
                    status="published",
                    version=3,
                    notes="Previous day published demonstration roster.",
                    created_by=officer.id,
                    submitted_by=officer.id,
                    approved_by=ipf.id,
                    published_by=ipf.id,
                )
                db.add(y_roster)
                db.flush()
                db.add(
                    Assignment(
                        roster_id=y_roster.id,
                        post_id=bud_post.id,
                        roster_date=yesterday,
                        duty_location_id=bud_locs[1].id,
                        shift_id=shifts_bud["MORNING"].id,
                        staff_id=bud_staff[5].id,
                        source_type="manual",
                        created_by=officer.id,
                    )
                )
                db.add(
                    RosterApproval(
                        roster_id=y_roster.id,
                        action="published",
                        from_status="approved",
                        to_status="published",
                        actor_id=ipf.id,
                        remarks="Approved and published for demonstration.",
                    )
                )

            # Sample leave, rest, sick, and outstation demonstration records
            db.add(
                LeaveRecord(
                    post_id=bud_post.id,
                    staff_id=bud_staff[13].id,
                    category="CL",
                    start_date=today,
                    end_date=today + timedelta(days=2),
                    reason="Family personal leave (Demo)",
                    status="approved",
                    created_by=officer.id,
                    approved_by=ipf.id,
                )
            )
            db.add(
                LeaveRecord(
                    post_id=bud_post.id,
                    staff_id=bud_staff[14].id,
                    category="R",
                    start_date=today,
                    end_date=today,
                    reason="Weekly rest (Demo)",
                    status="approved",
                    created_by=officer.id,
                    approved_by=ipf.id,
                )
            )
            db.add(
                LeaveRecord(
                    post_id=bud_post.id,
                    staff_id=bud_staff[15].id,
                    category="SICK",
                    start_date=today,
                    end_date=today + timedelta(days=1),
                    reason="Medical rest (Demo)",
                    status="approved",
                    created_by=officer.id,
                    approved_by=ipf.id,
                )
            )
            db.add(
                LeaveRecord(
                    post_id=bud_post.id,
                    staff_id=bud_staff[16].id,
                    category="CR",
                    start_date=today + timedelta(days=1),
                    end_date=today + timedelta(days=1),
                    reason="Compensatory rest request (Demo)",
                    status="pending",
                    created_by=officer.id,
                )
            )
            db.add(
                ExternalDeployment(
                    post_id=bud_post.id,
                    staff_id=bud_staff[17].id,
                    assignment_type="training",
                    destination="Zonal Training Centre (Demo)",
                    start_date=today,
                    end_date=today + timedelta(days=4),
                    reference_no="DEMO/TRG/2026/014",
                    status="active",
                    remarks="Refresher drill course (Demo)",
                    created_by=officer.id,
                )
            )

    db.commit()
