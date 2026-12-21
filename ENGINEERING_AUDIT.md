# WardrobeOS — Engineering Audit & Stabilization Report (Milestone 7)

> **Date:** 2026-12-20  
> **Scope:** Backend (FastAPI / SQLAlchemy 2.0 / Alembic / SQLite / Pillow), Image Storage, Mobile App (React Native / Expo / TypeScript / NativeWind), Security, and Automated Tests.

---

## 1. Executive Summary

A full engineering audit was completed across the Milestone 1–6 implementation without rewriting working components or introducing new dependencies, AI features, or cloud services. Six concrete bugs/weaknesses were identified and fixed immediately, a read-only storage integrity utility was added, and automated backend tests were expanded from **21** to **27** passing tests.

---

## 2. Findings, Severity & Fixes

| # | Area | Severity | Finding | Fix Status |
| --- | --- | --- | --- | --- |
| 1 | **Alembic / SQLite** | **High** | `backend/alembic/env.py` ran `connection.exec_driver_sql("PRAGMA foreign_keys = ON")` directly on the active SQLAlchemy 2.0 connection before `context.begin_transaction()`, causing an implicit transaction that prevented `alembic_version` from committing cleanly and broke `downgrade base` → `upgrade head` round-trips. | **Fixed.** Moved `PRAGMA foreign_keys = ON` into a SQLAlchemy `connect` event listener on the engine so it executes prior to any transaction. Verified with `test_alembic_upgrade_downgrade_upgrade_round_trip`. |
| 2 | **Image Storage / Rollback** | **High** | `ImageService.replace_image()` overwrote the existing thumbnail (and same-extension original) directly before the SQLite commit completed. If the DB commit failed, the previous files were permanently lost. | **Fixed.** Snapshots existing original (when same path) and thumbnail bytes before overwriting and atomically restores them on any exception. Verified with `test_replace_image_rolls_back_files_when_db_commit_fails`. |
| 3 | **Mobile / Performance** | **High** | `WardrobeScreen.tsx` listed `categories` inside `fetchPage`'s `useCallback` dependencies and called `fetchPage` from `useFocusEffect`, causing an immediate duplicate `GET /api/v1/clothing` request after categories loaded. `searchQuery` also triggered an API request on every keystroke. | **Fixed.** Tracked category load state with `useRef` and added a 300 ms debounce for `searchQuery`. |
| 4 | **Mobile / API Client** | **Medium** | `WardrobeApiClient.request()` called `JSON.parse(rawText)` without guarding against non-JSON responses (e.g., HTML error pages from a proxy or firewall), misreporting them as `NETWORK_UNREACHABLE`. | **Fixed.** Wrapped `JSON.parse` in `try/catch` so non-JSON HTTP errors surface the real HTTP status code. |
| 5 | **Image Caching** | **Medium** | `GET /api/v1/media/{image_id}/{variant}` returned `Cache-Control: immutable` even though `PUT /api/v1/clothing/{item_id}/images/{image_id}` can replace bytes at the same URL. Additionally, `ClothingCard.tsx` omitted `?v=<uploaded_at>` cache-busting query params. | **Fixed.** Updated server header to `private, max-age=3600, must-revalidate` and appended `?v=<uploaded_at>` in `ClothingCard.tsx`. |
| 6 | **Storage Observability** | **Medium** | No utility existed to detect missing originals, missing thumbnails, orphaned files in `data/clothing_images/`, or stale files in `data/tmp/`. | **Fixed.** Added `backend/app/services/storage_integrity.py` (CLI: `poetry run python -m app.services.storage_integrity`) with automated test coverage. |
| 7 | **Security / LAN Exposure** | **Medium** | API binds to `0.0.0.0:8000` for Wi-Fi access without device-token authentication yet. | **Documented (Proposed).** Lightweight local device-pairing design documented in Section 4 below and in `API_DESIGN.md` — deferred so current local dev workflows remain intact. |
| 8 | **Backend / Taxonomy Service** | **Low** | `ClothingRepository.list_items()` uses unindexed `ILIKE '%q%'` for name search. Acceptable for personal wardrobes (hundreds to low thousands of items). | **Remaining Limitation.** Upgrade to SQLite FTS5 when collection size warrants it. |
| 9 | **Image Primary Invariant** | **Low** | `PATCH /api/v1/clothing/{item_id}/images/{image_id}` allows setting `is_primary=false` on the sole primary image, leaving 0 primary flags until another is promoted (UI falls back to the first image). | **Remaining Limitation.** Acceptable; UI already falls back gracefully. |
| 10 | **Upstream Warnings** | **Low** | FastAPI/Starlette emit `asyncio.iscoroutinefunction` and `anyio` deprecation warnings under Python 3.14; Alembic warns about `path_separator` on `Config()`. | **Remaining Limitation.** Upstream library deprecations; no runtime impact. |

---

## 3. Audit Highlights by Domain

### Backend & Database Integrity
- Clean modular separation (`api/` → `services/` → `repositories/` → `models/`).
- SQLite pragmas (`foreign_keys=ON`, `journal_mode=WAL`, `synchronous=NORMAL`, `busy_timeout=5000`, `temp_store=MEMORY`) enforced on every connection.
- Foreign key constraints, `ON DELETE CASCADE` (images, M2M seasons/occasions), `ON DELETE RESTRICT` (categories), `ON DELETE SET NULL` (subcategories/brands), non-negative price check, 3-char currency check, and partial unique primary-image index all verified.
- Seed script (`app/database/seed.py`) confirmed idempotent (6 categories, 28 subcategories, 5 seasons, 8 occasions).
- UTC timezone-aware timestamps used consistently via `datetime.now(tz=UTC)`.

### Image Storage
- Original photos are **never** re-compressed, resized, or overwritten on upload — verified byte-for-byte in `test_original_image_preserved_byte_for_byte_and_cache_headers`.
- Atomic temp-file + `fsync` + `os.replace` writes used for all original and thumbnail writes.
- Corrupt/non-image uploads are rejected with `415 UNSUPPORTED_MEDIA_TYPE` before creating any DB rows or disk files.
- Per-item storage layout (`data/clothing_images/<item_id>/original/` and `thumbnails/`) cleans up empty directories on deletion.

### Security Review
- **Path traversal:** Protected by `resolve_safe_path()`; clients never pass raw filesystem paths.
- **Upload validation:** Enforces MIME allow-list, Pillow magic-byte decoding, JPEG/PNG/WebP format allow-list, `Image.MAX_IMAGE_PIXELS = 40_000_000`, and configurable `max_upload_bytes` (default 25 MiB).
- **Response headers:** `X-Content-Type-Options: nosniff` on all media responses.
- **Error leakage:** Unexpected exceptions log full tracebacks server-side and return sanitized JSON envelopes with `request_id`.
- **CORS:** Explicit allow-list via `WARDROBEOS_CORS_ORIGINS`.

---

## 4. Proposed Lightweight Local Device Pairing (LAN Only)

No remote internet access or cloud accounts are needed:
1. On startup (or via CLI `poetry run python -m app.core.pairing`), the laptop generates a single-use 6-digit pairing code (5-minute TTL) or prints it alongside the laptop's LAN IP.
2. Mobile submits `POST /api/v1/auth/pair` with `{ pairing_code, device_name, platform }`.
3. Backend stores a SHA-256 hash of a newly generated opaque bearer token in a `client_devices` table and returns the plaintext token **once** to the phone.
4. Mobile stores the token in `expo-secure-store` and sends `Authorization: Bearer <token>` on API requests.
5. Users can list/revoke paired devices from the laptop or Settings screen.

---

## 5. Verification Results

- **Backend lint:** `ruff check app tests alembic/env.py` — **All checks passed.**
- **Backend tests:** `pytest` — **27 passed** across `test_config.py`, `test_health.py`, `test_database.py`, `test_api_v1.py`, and `test_audit_stabilization.py`.
- **Mobile type-check:** `npx tsc --noEmit` — **Passed with 0 errors.**
