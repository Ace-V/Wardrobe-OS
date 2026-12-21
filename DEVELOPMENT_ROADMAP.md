# WardrobeOS — Development Roadmap

> **Status:** Proposed (awaiting architecture review)  
> **Strategy:** Incremental vertical slices — ship a rock-solid, zero-AI local-first MVP before optional web dashboard and AI integrations.  
> **Last Updated:** 2026-12-20

---

## Roadmap Overview

```mermaid
flowchart LR
    M0["M0: Foundation\n& Environment"] --> M1["M1: Backend Core\n& Database"]
    M1 --> M2["M2: Media Pipeline\n& Device Pairing"]
    M2 --> M3["M3: Mobile Core\n& Camera Capture"]
    M3 --> M4["M4: Search, Filter,\nPurchase & Availability"]
    M4 --> M5["M5: Hardening, Backup\n& MVP Release"]
    M5 --> M6["M6: Future\nWeb Dashboard"]
    M5 --> M7["M7: Future Optional AI\n(Ollama & Groq)"]
```

> **Review Gate:** Implementation of **M0** begins only after the user reviews and approves [ARCHITECTURE.md](./ARCHITECTURE.md), [DATABASE_DESIGN.md](./DATABASE_DESIGN.md), [API_DESIGN.md](./API_DESIGN.md), and this roadmap.

---

## Milestone Breakdown

### Milestone 0 — Repository Foundation & Environment Verification
**Goal:** Establish reproducible local tooling and verify Python/Node compatibility before writing application code.

**Deliverables:**
- Initialize Git repository and root `.gitignore` (ignore `data/`, `.env`, `node_modules/`, `__pycache__/`, `.expo/`, backups).
- Install **Poetry** and validate Python dependency resolution on `Python 3.14.3` (or install/pin Python `3.12`/`3.13` if any core wheel such as `pydantic-core`, `pillow`, or optional `pillow-heif` lacks a wheel).
- Validate **Expo SDK** compatibility with `Node v24.14.0` (or pin Node 22 LTS via version manager if required).
- Create empty skeleton folders (`backend/`, `mobile/`, `docs/adr/`, `web/` placeholder) matching [ARCHITECTURE.md](./ARCHITECTURE.md).
- Configure code quality tooling: `ruff` + `mypy` (or `pyright`) + `pytest` for backend; ESLint + TypeScript strict mode for mobile.
- Record finalized environment choices as ADR-0001 in `docs/adr/`.

**Exit Criteria:**
- `poetry check` / `poetry run pytest` runs cleanly on an empty test suite.
- Blank Expo + NativeWind app launches successfully on a physical phone or simulator over local Wi-Fi.
- Windows Firewall rule for local development documented and tested.

---

### Milestone 1 — Backend Core, Database Schema & CRUD API
**Goal:** Working local FastAPI server with SQLite (WAL + FTS5), Alembic migrations, seeded taxonomy, and tested core CRUD endpoints.

**Deliverables:**
- `app/core/`: `config.py` (Pydantic Settings), `logging.py` (`request_id`), `exceptions.py` (standard error envelope), `paths.py` (safe path resolution).
- `app/db/`: SQLAlchemy 2.0 `DeclarativeBase`, session factory with mandatory SQLite pragmas (`foreign_keys`, `WAL`, `busy_timeout`), `seed.py` (default categories & canonical colors).
- Initial Alembic migration (`render_as_batch=True`) creating all core tables + FTS5 virtual table + sync triggers.
- `app/repositories/` & `app/services/` for:
  - `clothing_items` (CRUD, soft delete, restore, archive, favorite, `item_attributes`).
  - `categories` (hierarchical tree), `storage_locations`, `colors`, `tags` (typed), brand autocomplete.
  - `purchase_records` (1:0..1 optional CRUD).
  - `availability_events` (atomic status change + history endpoint).
- `Idempotency-Key` support on `POST /api/v1/items`.
- `GET /api/v1/health` and `GET /api/v1/info` (`ai.enabled: false`).
- Unit & integration tests using isolated temp SQLite databases.

**Exit Criteria:**
- Full CRUD, taxonomy, purchase, availability history, soft-delete/restore, and FTS5 sync pass automated tests.
- `/openapi.json` matches [API_DESIGN.md](./API_DESIGN.md) with zero schema warnings.

---

### Milestone 2 — Filesystem Media Pipeline & Local Device Pairing
**Goal:** Safe original photo storage, Pillow thumbnail/medium generation, authenticated media serving, and LAN device pairing.

**Deliverables:**
- `app/storage/local.py`: `LocalDiskStorage` with atomic staging (`media/tmp/` → `media/originals/YYYY/MM/<id>.<ext>`), cleanup on failure, and path traversal guards.
- `app/services/media_service.py`: streaming size limit check, magic-byte image validation (reject non-images/SVG), decompression bomb protection, SHA-256 hashing + duplicate warning, `ImageOps.exif_transpose()`, WebP derivation (`thumb` ~320px, `medium` ~1024px) stripping GPS/EXIF from derivatives.
- `app/workers/task_runner.py`: lightweight background runner (plus benchmark comparing sync `thumb` generation vs async).
- Image endpoints: upload (`Idempotency-Key`), list, patch (`is_primary`, `sort_order`), delete (DB + disk), and `GET /api/v1/media/{image_id}/{variant}` with `ETag` and `304 Not Modified`.
- `app/services/pairing_service.py`: one-time short-lived pairing code CLI/QR output, `POST /api/v1/auth/pair`, hashed bearer tokens in `client_devices`, list/revoke devices.
- Maintenance CLI command to verify media consistency (detect missing files / orphan files / regenerate missing derived WebPs).

**Exit Criteria:**
- JPEG/PNG/WebP photos (including EXIF-rotated phone photos) upload cleanly, preserve exact original bytes, and generate correctly oriented WebP thumbnails/previews.
- Unauthenticated LAN requests (other than `/health` and `/auth/pair`) receive `401`.
- Hard-deleting an item removes both DB rows and disk files with zero leftovers.

---

### Milestone 3 — Mobile App Core, Pairing & Camera Capture
**Goal:** End-to-end mobile workflow on a real phone: pair with laptop, capture or pick a clothing photo, create an item, and browse the wardrobe grid.

**Deliverables:**
- Expo Router navigation shell (`_layout.tsx`, `connect.tsx`, tabs: Wardrobe, Search, Add, Settings, item detail & edit screens).
- Server connection & pairing flow (QR scan + manual URL/code entry), token persisted in `expo-secure-store`.
- Typed API client layer (`src/api/`) with bearer auth injection, `Idempotency-Key` generation, timeouts, and normalized error handling.
- Add-item flow with direct **mobile camera capture** (`expo-camera`) and **gallery picker** (`expo-image-picker`), preview, and upload progress feedback.
- Wardrobe grid loading `thumb` WebP variants with pull-to-refresh, pagination, empty/loading/offline states, and graceful "Laptop unreachable" banner.
- Item detail screen showing `medium` gallery, attributes, edit, and delete/restore.
- iOS ATS (`NSAllowsLocalNetworking`) and Android local-network cleartext HTTP config validated on real hardware.

**Exit Criteria:**
- User can photograph a shirt on their phone, save it to the laptop's SQLite + filesystem over home Wi-Fi, close/reopen the app, and immediately browse the thumbnail grid.
- Duplicate-item retry test passes when toggling Wi-Fi off/on during creation.

---

### Milestone 4 — Search, Multi-Facet Filtering, Purchase & Availability UX
**Goal:** Complete every functional requirement cleanly across mobile and backend.

**Deliverables:**
- Backend: full combined FTS5 + facet filter query (`category_id` with subcategory expansion, `color_id`, `tag_id`, `location_id`, `brand`, `availability_status`, `condition`, `is_favorite`, `price_cents` range, `purchased_at` range, sorting).
- Mobile:
  - Debounced search bar + multi-facet filter sheet + active filter chips + sort selector.
  - Taxonomy management / quick-create pickers (custom tags, colors, storage locations, brand autocomplete).
  - Flexible custom attributes editor on items.
  - Purchase tracking form (date, store, price in configured currency, payment method, warranty/return dates, notes).
  - Quick availability status switcher (e.g., *Available → Laundry → Available*) with status history timeline view.
  - Favorites, archive toggle, and Trash (soft-deleted items with Restore & Permanent Delete).
- Lightweight local draft/upload retry queue so captures survive temporary Wi-Fi disconnects.

**Exit Criteria:**
- Real personal wardrobe test (e.g., 50+ items photographed) feels fast, searchable, and accurate without any AI involvement.

---

### Milestone 5 — Hardening, Backups, Diagnostics & MVP Release (`v0.1.0`)
**Goal:** Production-quality local reliability for daily personal use.

**Deliverables:**
- `POST /api/v1/system/backup` + CLI backup script using SQLite online `.backup()` API.
- `GET /api/v1/system/stats` surfaced in mobile Settings/Dashboard summary (total items, status breakdown, storage footprint).
- Optional export utility (JSON metadata manifest + media directory reference or ZIP archive).
- One-command laptop launcher script (prints LAN IP, checks migrations, displays pairing QR code, starts FastAPI).
- Structured log rotation & cleanup of stale `media/tmp/` files and expired `idempotency_keys`.
- End-to-end backup & restore drill (verify restoring onto a clean data directory recovers DB + photos intact).
- Tag `v0.1.0` MVP release.

**Exit Criteria:**
- Backup, restore, and media-verification drills succeed 100%.
- Zero unresolved critical bugs in CRUD, uploads, search, pairing, or deletion.

---

## Post-MVP Expansion Milestones (Optional)

### Milestone 6 — Desktop / Web Dashboard (`web/`)
- Generate TypeScript API types from backend `/openapi.json`.
- Build local SPA (e.g., React + Vite + TypeScript + Tailwind) inside `web/`.
- Add short-lived HMAC signed URLs (or `HttpOnly` cookie auth) for browser `<img>` media loading and enable CORS allow-list.
- Desktop-strength features: bulk CSV/JSON import, batch tagging & status updates, side-by-side duplicate photo cleanup, spend/wardrobe analytics charts, drag-and-drop photo management.

### Milestone 7 — Optional AI Integration (Ollama & Groq)
- Keep AI **disabled by default** (`WARDROBEOS_AI_PROVIDER=disabled`).
- Add Alembic migration for `ai_jobs` and `ai_suggestions` if not already created.
- Implement `OllamaAIProvider` (local HTTP to Ollama — 100% offline, zero external data egress).
- Implement `GroqAIProvider` (strictly opt-in via user-supplied API key, explicit privacy confirmation before sending any image/metadata).
- Enable `/api/v1/ai/*` endpoints and review UI in mobile/web so users explicitly accept/reject every AI suggestion before it touches canonical wardrobe records.
- Future AI capabilities: auto-suggest category/colors/material/description from photo, natural-language search filter parsing, weather/occasion-aware outfit suggestions using `available` items only.

### Milestone 8 — Optional Quality-of-Life Enhancements
- mDNS/Zeroconf discovery fallback (`wardrobeos.local`).
- Optional **Tailscale / WireGuard** setup guide for secure away-from-home access without cloud servers.
- Optional HEIC support (`pillow-heif`) once verified on the target Python version.
- Wear log tracking (cost-per-wear analytics derived from `purchase_records` + wear count).
- Outfit collections (many-to-many outfit builder referencing `clothing_items`).

---

## Key Risk Register

| Risk | Likelihood | Impact | Mitigation Milestone |
| --- | --- | --- | --- |
| Python 3.14 wheel incompatibility (or Poetry missing) | Medium | High | Validate immediately in **M0**; fall back to Python 3.12/3.13 venv if needed. |
| Expo SDK / Node 24 mismatch | Medium | Medium | Verify in **M0**; pin Node 22 LTS if Expo tooling flags issues. |
| LAN firewall / IP drift blocking mobile app | High | Medium | Document Private-network firewall rule & print IP at startup (**M0/M2**); easy URL edit in mobile Settings (**M3**). |
| iOS/Android HTTP cleartext restriction | High | Medium | Configure local-network exceptions early in **M0/M3** and test on real device, not just emulator. |
| DB ↔ disk orphan drift | Low | High | Atomic staging, rollback unlink, hard-delete cleanup, and `verify-media` CLI (**M2/M5**). |
| SQLite backups corrupted during live writes | Low | High | Exclusively use SQLite online `.backup()` API (**M5**), never raw file copy while running. |
| Scope creep into AI/web before MVP works | Medium | High | Enforce **M5 MVP gate** before starting M6 or M7. |
