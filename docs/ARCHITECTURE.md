# RPF Duty Manager — Architecture Overview

## Layered Design

- **Frontend (`frontend/`)**: React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query, React Hook Form + Zod, Lucide icons, and local `i18next` bundles (`en`, `hi`, `mr`) with bundled Noto Sans / Noto Sans Devanagari fonts.
- **Backend (`backend/`)**: FastAPI (`app/api/v1/`), SQLAlchemy 2.0 ORM (`app/models/`), Pydantic v2 schemas (`app/schemas/`), domain services (`app/services/`), and Alembic migrations (`migrations/`).
- **Database**: PostgreSQL 17 relational schema with UUID primary keys, foreign-key constraints, check constraints, unique constraints, and operational indexes.

## Core Operational Principles

1. **Manual Duty Allocation**: Duty rosters are strictly manual. Automated logic is restricted to conflict validation (`conflict_service.py`), staff availability calculation, warnings, and report generation.
2. **Optimistic Concurrency Control**: Every roster has a `version` counter checked atomically on assignment mutations and workflow transitions (`HTTP 409 Conflict` on stale writes).
3. **Immutable Revision History**: Published rosters cannot be edited silently; `POST /api/v1/rosters/{id}/revise` records a full JSONB snapshot in `roster_revisions` with a mandatory reason and actor attribution.
4. **OCR Human-in-the-Loop**: `ocr_service.py` preprocesses scans with OpenCV (grayscale, upscale, bilateral denoise, CLAHE, minAreaRect deskew) and runs Tesseract (`eng+hin+mar`). Uncertain matches are highlighted and never auto-published; verified rows commit only into a `draft` roster.
5. **Unicode Devanagari Reporting**: `pdf_service.py` uses ReportLab 5 + `uharfbuzz` HarfBuzz shaping with `Nirmala.ttc` (and bundled Noto Sans / Noto Sans Devanagari fallback) so Hindi and Marathi conjuncts render accurately in A4 landscape official charts.
