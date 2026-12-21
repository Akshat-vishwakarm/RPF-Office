# Security & Operational Controls

1. **Password Storage**: Passwords are hashed using **Argon2id** (`argon2-cffi`, time_cost=3, memory_cost=65536, parallelism=2).
2. **Session Authentication**: Logins issue 48-byte URL-safe opaque session tokens stored in `HttpOnly; SameSite=Lax` cookies (`COOKIE_SECURE=true` recommended behind HTTPS termination). Only HMAC-SHA256 digests (`SECRET_KEY`) are persisted in `user_sessions`.
3. **CSRF Protection**: State-changing endpoints (`POST`, `PUT`, `PATCH`, `DELETE`) require double-submit validation matching the `rpf_csrf` cookie and `X-CSRF-Token` header against the server session's CSRF token.
4. **RBAC & Cross-Post IDOR Prevention**: Every endpoint enforces backend RBAC permissions (`require_permissions(...)`) and post authorization (`ensure_post_access(...)`). Restricted contact fields (`phone`, `email`, `emergency_contact`) are redacted unless the caller holds `staff:view_contact`.
5. **Rate Limiting & Audit Logging**: Login and OCR upload endpoints apply sliding-window rate limits (`429 Too Many Requests`). Authentication events, staff lifecycle changes, duty assignments, leave approvals, roster transitions, report exports, and user permission edits are recorded in append-only `audit_logs`.
6. **File Upload Safety**: OCR uploads verify allowed extensions (`.jpg`, `.jpeg`, `.png`, `.pdf`), MIME types, maximum size (`MAX_UPLOAD_SIZE_MB`), and image/PDF decodability before saving to restricted storage (`backend/storage/uploads/`) with configurable retention expiry (`OCR_RETENTION_DAYS`). No static unauthenticated upload route is exposed.
7. **Synthetic Data Only**: All seeded identities, employee IDs, posts, and credentials are fictional demonstration records. Never commit `.env` or operational data.
