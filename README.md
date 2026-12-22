# RPF Desk — Digital Duty Deployment Register

**RPF Desk** digitizes the official Railway Protection Force (RPF) paper-based **Daily Duty Deployment Register** into an authentic, editable HTML table register backed by **PostgreSQL**, **FastAPI**, **React 19 + TypeScript**, **OpenPyXL Excel**, and **ReportLab + HarfBuzz Unicode PDF** exports with full **English**, **Hindi (हिन्दी)**, and **Marathi (मराठी)** support.

> **Important Security Notice:** All seeded users, RPF posts, and sample sheet rows are **synthetic demonstration data only**. Never store real operational RPF deployments or employee PII without formal authorization, HTTPS, and approved hosting controls.

---

## 1. Architecture Overview

- **Backend (`backend/`)**:
  - **FastAPI** REST API under `/api/v1/` (`auth`, `posts`, `users`, `roles`, `sheets`, `audit-logs`).
  - **PostgreSQL 17** with normalized schema (`users`, `roles`, `permissions`, `user_roles`, `user_posts`, `user_sessions`, `posts`, `daily_sheets`, `duty_entries`, `rest_entries`, `leave_entries`, `sick_overstay_entries`, `staff_strength_entries`, `sheet_revisions`, `audit_logs`) managed by **Alembic** migrations.
  - **Authentication & RBAC**: Argon2id password hashing (`argon2-cffi`), HttpOnly HMAC-SHA256 session cookies (`rpf_session`), CSRF double-submit token enforcement (`X-CSRF-Token`), brute-force login rate limiting, cross-post IDOR enforcement, optimistic concurrency versioning, and append-only audit logs.
  - **Fault-Tolerant Submission & Exports**: Submitting a sheet commits PostgreSQL state first, then generates a formatted 9-column A4 Landscape Excel workbook (`DAILY DUTY REGISTER`, saved privately as `RPF_DUTY_{POST_CODE}_{DD-MM-YYYY}.xlsx`). If Excel creation fails, submitted data remains intact in PostgreSQL and provides a **Retry Excel Generation** workflow.
  - **Devanagari PDF Generation**: ReportLab + `uharfbuzz` HarfBuzz shaping renders English, Hindi, and Marathi text and tables in A4 Landscape.

- **Frontend (`frontend/`)**:
  - **React 19**, **TypeScript**, **Vite**, **Tailwind CSS v4**, **Lucide React**, **React Router**, **React Hook Form + Zod**, **i18next**.
  - **Digital Duty Register UI**: Spreadsheet-like editable HTML `<table>` preserving exact original paper register sections:
    - Header (`DUTY DEPLOYMENT OF RPF POST`, Date + auto-computed Day of week, Office designation)
    - **Section A**: Main Duty Deployment Table (12 beats × 3 shifts `19:00 TO 07:00`, `07:00 TO 15:00`, `15:00 TO 23:00`)
    - **Section B**: Additional Duties (`ABH Out Post ULNR STN` through `T C CHECKING`, merged-shift `Local Divyang Coach T/E` & `T/E DUTY`, and add/remove numbered `Out Stn & Others Duties`)
    - **Section C / D / E**: Right-hand `Rest + CR + GH`, `LEAVE`, and `SICK / OVERSTAY` tables
    - **Section F**: Bottom `Staff Strength Summary` (`Sanctioned`, `Present`, `R+CR`, `Leave`, `Sick`, `OS/Absent`, `Total Present`) with manual preservation, reconciliation warnings, and explicit **Calculate Totals** action.

---

## 2. Environment Variables

Copy `.env.example` to `.env` (never commit `.env`):

| Variable | Description |
|---|---|
| `APP_NAME` | Application title (`RPF Desk - Digital Duty Register`) |
| `ENVIRONMENT` | Runtime environment (`development` / `production`) |
| `SECRET_KEY` | Random secret key (>= 32 chars) used for HMAC session hashing |
| `DATABASE_URL` | Primary PostgreSQL SQLAlchemy URL |
| `TEST_DATABASE_URL` | Isolated PostgreSQL URL for Pytest suite |
| `SESSION_COOKIE_NAME` | HttpOnly session cookie name (`rpf_session`) |
| `CSRF_COOKIE_NAME` | Double-submit CSRF cookie name (`rpf_csrf`) |
| `SESSION_TTL_MINUTES` | Session timeout in minutes (default `480`) |
| `COOKIE_SECURE` | Set `true` in HTTPS production environments |
| `COOKIE_SAMESITE` | Cookie SameSite policy (`lax` / `strict`) |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `EXCEL_STORAGE_DIR` | Private server directory for archived submitted Excel files |
| `PDF_FONT_PRIMARY` | Path to Devanagari-capable TTF/TTC font (fallback uses bundled Noto fonts) |

---

## 3. Setup, Database Migrations & Running Locally

### Prerequisites
- Python 3.12+ (tested on Python 3.14.6)
- Node.js 20+ & npm (tested on Node 24.20.0)
- PostgreSQL 15+ (`rpf_desk` and `rpf_desk_test` databases created)

### Database Migrations & Seeding
```powershell
cd backend
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m app.seed
```

To generate a new migration after model changes:
```powershell
cd backend
python -m alembic revision --autogenerate -m "describe_change"
python -m alembic upgrade head
```

### Run Backend Server
```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
API docs are available at `http://127.0.0.1:8000/api/docs`.

### Run Frontend Dev Server
```powershell
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173`.

---

## 4. Synthetic Demo Test Credentials

All accounts share the synthetic demo password **`RpfDeskDemo@2026!`**:

| Username | Role | Post Access | Capabilities |
|---|---|---|---|
| `officer_demo` | Duty Officer | `BUD` (`BADLAPUR`) | Create drafts, edit sheets, submit sheets, export Excel/PDF |
| `approver_demo` | IPF / Authorized Approver | `BUD` (`BADLAPUR`) | Create, edit, submit, **create authorized revisions**, view audit logs |
| `admin_demo` | Administrator | All Posts (`BUD`, `VGI`, ...) | Manage posts, users, roles, audit logs, and sheets |
| `viewer_demo` | Viewer | `BUD` (`BADLAPUR`) | Read-only sheet viewing and Excel/PDF export |
| `vgi_officer_demo` | Duty Officer | `VGI` (`VANGANI`) | Scoped exclusively to Post `VGI` (cross-post IDOR isolation test) |

---

## 5. Automated Verification Commands

### Backend Tests (Pytest against PostgreSQL `rpf_desk_test`)
```powershell
cd backend
python -m pytest -v
```

### Frontend Typecheck, Vitest & Build
```powershell
cd frontend
npm run lint
npm test
npm run build
```

### End-to-End Browser & Export Verification
Ensure backend (`127.0.0.1:8000`) and frontend (`127.0.0.1:5173`) are running, then execute:
```powershell
node scripts/verify_e2e.mjs
```
