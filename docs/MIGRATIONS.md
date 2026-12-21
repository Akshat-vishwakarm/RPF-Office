# Database Migrations Guide

RPF Duty Manager uses **Alembic** with SQLAlchemy 2.0 metadata (`backend/app/models/`) and never creates tables implicitly at FastAPI startup.

## Common Commands (run inside `backend/`)

```powershell
# Apply all pending migrations to DATABASE_URL from .env
python -m alembic upgrade head

# Inspect current revision
python -m alembic current

# Generate a new migration after editing SQLAlchemy models
python -m alembic revision --autogenerate -m "describe_change"

# Roll back one revision
python -m alembic downgrade -1
```

## Initial Schema (`cc6718dfa97f_initial_schema`)

Creates all relational tables:
- Identity & RBAC: `users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `user_posts`, `user_sessions`, `user_preferences`
- Organization: `posts`, `ranks`, `staff`, `duty_locations`, `shifts`
- Duty Deployment: `rosters`, `assignments`, `roster_approvals`, `roster_revisions`
- Absence & External Duty: `leave_records`, `external_deployments`
- Audit, OCR & Config: `audit_logs`, `import_jobs`, `roster_import_rows`, `system_settings`
