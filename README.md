# RPF Duty Manager

Enterprise web application for digitizing the Railway Protection Force (RPF) duty deployment register with manual duty allocation, backend conflict detection, multi-post RBAC, leave & outstation tracking, OpenCV + Tesseract OCR paper chart digitization, official multilingual PDF/Excel reports, and full English / Hindi (`हिन्दी`) / Marathi (`मराठी`) localization.

> **Important**: All seeded employees, posts, locations, and credentials are **fictional synthetic demonstration data only**. Do not populate or deploy operational staff records without formal authorization and HTTPS hosting.

---

## Technology Stack

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query, React Hook Form, Zod, i18next, Lucide Icons, Vitest, React Testing Library, Playwright
- **Backend**: Python, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, PostgreSQL 17, Argon2id (`argon2-cffi`), HTTP-only cookie sessions + CSRF protection
- **Documents & OCR**: OpenCV, Tesseract OCR (`eng`, `hin`, `mar`), `pypdfium2`, ReportLab + `uharfbuzz` HarfBuzz Devanagari shaping, OpenPyXL, Pillow

---

## Environment Configuration

Copy `.env.example` to `.env` and set strong local/production secrets (never commit `.env`):

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (`postgresql+psycopg2://...`) |
| `TEST_DATABASE_URL` | Isolated PostgreSQL test database connection string |
| `SECRET_KEY` | Keyed HMAC secret for session token digests |
| `COOKIE_SECURE` | Set `true` under HTTPS in production (`false` for local HTTP dev) |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins |
| `TESSERACT_CMD` | Full path to `tesseract.exe` (or empty if on `PATH`) |
| `TESSDATA_PREFIX` | Directory containing `eng.traineddata`, `hin.traineddata`, `mar.traineddata` |
| `PDF_FONT_PRIMARY` / `PDF_FONT_BOLD` | Optional path to Devanagari `.ttc` / `.ttf` font (falls back to bundled Noto Sans Devanagari) |

---

## Setup & Running Locally

### 1. Apply Database Migrations & Seed Synthetic Data

```powershell
cd backend
python -m alembic upgrade head
python -m app.seed
```

### 2. Start Backend & Frontend

```powershell
# Terminal 1 (Backend API on http://127.0.0.1:8000)
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 (Frontend UI on http://127.0.0.1:5173)
cd frontend
npm install
npm run dev
```

Or using Docker Compose:

```powershell
docker compose up --build
```

OpenAPI interactive docs are available at `http://127.0.0.1:8000/api/docs`.

---

## Synthetic Development Credentials

Seeded by `python -m app.seed` (all synthetic demo accounts share password `RpfDemo@2026!`):

| Role | Username | Password | Scope |
|---|---|---|---|
| **Admin** | `admin_demo` | `RpfDemo@2026!` | All posts, users, roles, audit logs, settings |
| **IPF / Approver** | `ipf_demo` | `RpfDemo@2026!` | BUD & VGI posts, approve/publish/revise rosters, contact details |
| **Duty Officer** | `officer_demo` | `RpfDemo@2026!` | BUD post, create/edit/submit rosters, leave, OCR import |
| **Viewer** | `viewer_demo` | `RpfDemo@2026!` | BUD post, read-only published rosters & permitted report views |

---

## Running Automated Tests

```powershell
# Backend tests (Pytest + HTTPX against PostgreSQL test DB)
cd backend
python -m pytest -v

# Frontend unit tests (Vitest + React Testing Library)
cd frontend
npm test

# Frontend production build check
cd frontend
npm run build

# End-to-end tests (Playwright, with backend & frontend running)
cd frontend
npm run test:e2e
```

---

## Additional Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Database Migrations](docs/MIGRATIONS.md)
- [Security Controls](docs/SECURITY.md)
