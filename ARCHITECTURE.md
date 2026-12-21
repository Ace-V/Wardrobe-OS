# WardrobeOS — System Architecture

> **Status:** Updated Post-Milestone 7 Audit (Milestones 1–7 implemented)  
> **Scope:** Local-first personal digital wardrobe management system  
> **Last Updated:** 2026-12-20

> **Implementation Alignment Note (Milestone 7):** The implemented media layout stores files per item under `<WARDROBEOS_DATA_DIR>/clothing_images/<item_id>/original/` and `<WARDROBEOS_DATA_DIR>/clothing_images/<item_id>/thumbnails/` (with staging under `<WARDROBEOS_DATA_DIR>/tmp/`). See [ENGINEERING_AUDIT.md](./ENGINEERING_AUDIT.md) for verified audit findings, implemented fixes, and the proposed lightweight LAN device-pairing plan.

---

## 1. Existing Workspace Analysis

An inspection of `c:\Projects\WardrobeOS` confirmed:

- **Repository state:** The directory is completely empty and is **not** yet initialized as a Git repository. No existing source files, configs, or documentation were present to preserve or overwrite.
- **Host environment (Windows):**
  - **Python:** `3.14.3` installed at `C:\Python314\python.exe` (only registered interpreter via `py -0p`).
  - **Poetry:** Not installed / not available on `PATH`.
  - **Node.js / npm:** Node `v24.14.0`, npm `11.9.0`.
  - **Git:** `2.53.0.windows.2`.
- **Architectural implications of the baseline:**
  - Greenfield layout lets us establish clean module boundaries, strict typing, migrations, and OpenAPI contracts from day one.
  - Because `Python 3.14` is very new and `Node 24` is current (not LTS), Milestone 0 must validate dependency wheels (FastAPI, Pydantic, SQLAlchemy 2.0, Pillow, Alembic, optional `pillow-heif`) and Expo SDK compatibility early, before writing feature code.

---

## 2. Architectural Goals & Constraints

| Requirement | Architectural Response |
| --- | --- |
| **Local-first** | All authoritative state (SQLite DB + original images + derived previews) resides on the user's laptop. |
| **Primary DB on laptop** | Embedded SQLite database running in WAL mode with foreign keys enforced and FTS5 search. |
| **Original photos on filesystem** | Original untouched bytes saved under `WARDROBEOS_DATA_DIR/media/originals/`; never stored as SQLite BLOBs. |
| **Mobile ↔ laptop via REST** | FastAPI serves versioned JSON REST APIs (`/api/v1`) and media endpoints over the local Wi-Fi network (LAN). |
| **Functions without AI** | Zero AI calls in core paths. No AI dependencies are required to install or run the backend or mobile app. |
| **No mandatory cloud / paid APIs** | Zero SaaS accounts, object storage buckets, push services, or analytics telemetry. |
| **Future AI: Ollama & Groq** | Provider-agnostic `AIProvider` port inside `backend/app/ai/` with a default `DisabledAIProvider`, plus an async `ai_jobs` / `ai_suggestions` human-in-the-loop pattern. |
| **Future desktop/web dashboard** | Backend is UI-agnostic, emits a strict OpenAPI 3.1 schema, supports CORS allow-listing, and reserves `web/` in the repository. |
| **Package management** | **Poetry** (`backend/pyproject.toml`) for Python; **npm** (`mobile/package.json`) for React Native / Expo. |

---

## 3. High-Level System Architecture

WardrobeOS uses a **local client–server architecture** with strict separation between the **presentation clients** (mobile now, web/desktop later), the **application backend** (FastAPI on the laptop), and **local persistence** (SQLite + filesystem media store).

```mermaid
flowchart LR
    subgraph Mobile["Mobile Client (iOS / Android)"]
        RN["React Native + Expo\nTypeScript + NativeWind"]
        Cam["Camera / Gallery"]
        Cache["Local Cache & Upload Queue\n(SecureStore + Local Storage)"]
        Cam --> RN
        RN <--> Cache
    end

    subgraph FutureWeb["Future Client (Reserved)"]
        Web["Desktop / Web Dashboard\n(web/)"]
    end

    subgraph Laptop["User's Laptop (Single Source of Truth)"]
        subgraph Backend["FastAPI Backend (backend/)"]
            API["REST API Layer\n(/api/v1 + Auth Middleware)"]
            Svc["Domain Services\n(Items, Media, Taxonomy,\nPurchase, Availability, Backup)"]
            Repo["Repository Layer\n(SQLAlchemy 2.0 + FTS5)"]
            Pipe["Media Pipeline\n(Pillow: Validate, EXIF,\nThumb & Medium WebP)"]
            Worker["Local Background Runner\n(In-process Thread/Task Pool)"]
            AIPort["AI Provider Port\n(Default: Disabled)"]
        end

        DB[("SQLite DB\nwardrobe.db (WAL + FTS5)")]
        FS[("Laptop Filesystem\nmedia/originals/\nmedia/derived/\nbackups/")]

        API --> Svc
        Svc --> Repo
        Svc --> Pipe
        Svc --> Worker
        Worker --> Pipe
        Worker -. "Future Optional" .-> AIPort
        Repo --> DB
        Pipe --> FS
    end

    subgraph FutureAI["Future Optional AI Providers"]
        Ollama["Ollama\n(Local LLM / Vision)"]
        Groq["Groq API\n(Optional External)"]
    end

    RN -- "HTTP/REST over LAN\nBearer Token" --> API
    Web -. "HTTP/REST (OpenAPI)\nBearer / Signed URLs" .-> API
    AIPort -. "Disabled in MVP" .-> Ollama
    AIPort -. "Disabled in MVP" .-> Groq
```

### Key Architectural Decisions

1. **Layered Backend (Clean Pragmatism):**
   - `api/` handles HTTP translation, validation, auth, and serialization only.
   - `services/` owns business rules, transactions spanning DB + filesystem, and side effects.
   - `repositories/` encapsulates SQLAlchemy 2.0 queries, filtering, and FTS5 search so SQL never leaks into routers.
   - `storage/` abstracts disk operations (`LocalDiskStorage`) behind an interface, making testing with temporary directories trivial and keeping future backup/export simple.
   - `ai/` defines an isolated optional port (`DisabledAIProvider` by default). Core domain services never import `ollama` or `groq` SDKs.

2. **Immutable Originals + Derived Variants:**
   - Original uploaded photos are persisted **byte-for-byte** (after security/format validation) under date-partitioned UUID paths with SHA-256 digests.
   - Pillow derives `thumb` (~320px max edge, WebP) for fast mobile grid scrolling and `medium` (~1024px max edge, WebP) for detail views, respecting EXIF orientation tags.
   - Derived images are completely disposable and regenerable from originals if sizes or formats ever change.

3. **Human-in-the-Loop Future AI:**
   - When Ollama or Groq is eventually enabled, analysis runs asynchronously as an `ai_job` and stores proposed metadata (tags, colors, category, description) in `ai_suggestions`.
   - Suggestions **never overwrite user-authored fields silently**; the user explicitly accepts or rejects each suggestion.

---

## 4. Laptop Data Directory Layout

Runtime user data is strictly separated from source code. The root path is configured via `WARDROBEOS_DATA_DIR`:

- **Recommended default (production/personal use):**
  - Windows: `%LOCALAPPDATA%\WardrobeOS` (or a user-chosen synced/backed-up folder such as `D:\WardrobeOSData`).
  - macOS/Linux (portability): `~/.local/share/wardrobeos` / `~/Library/Application Support/WardrobeOS`.
- **Development override:** `./data/` inside the repo (explicitly listed in `.gitignore`).

```text
<WARDROBEOS_DATA_DIR>/
├── wardrobe.db                 # Primary SQLite database
├── wardrobe.db-wal             # SQLite Write-Ahead Log (managed by SQLite)
├── wardrobe.db-shm             # SQLite shared memory index (managed by SQLite)
├── media/
│   ├── originals/
│   │   └── YYYY/MM/<image_id>.<ext>   # Untouched original photos
│   ├── derived/
│   │   ├── thumb/<image_id>.webp      # Grid thumbnails (e.g., 320px max edge)
│   │   └── medium/<image_id>.webp     # Detail previews (e.g., 1024px max edge)
│   └── tmp/                           # Atomic upload staging (auto-cleaned on startup)
├── backups/
│   └── wardrobe-YYYYMMDD-HHMMSS.db    # Safe SQLite online backups
└── logs/
    └── wardrobeos.log                 # Rotating structured logs
```

---

## 5. Repository Directory Structure

```text
WardrobeOS/
├── README.md
├── ARCHITECTURE.md
├── DATABASE_DESIGN.md
├── API_DESIGN.md
├── DEVELOPMENT_ROADMAP.md
├── .gitignore
├── docs/
│   └── adr/                          # Architecture Decision Records
│
├── backend/                          # Python + FastAPI (Poetry)
│   ├── pyproject.toml                # Dependencies, scripts, lint/test config
│   ├── poetry.lock
│   ├── .env.example                  # Sample config (no secrets)
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/                 # Schema migration revisions
│   ├── app/
│   │   ├── main.py                   # App factory, lifespan hooks, middleware
│   │   ├── core/
│   │   │   ├── config.py             # Pydantic BaseSettings (env vars & defaults)
│   │   │   ├── logging.py            # Structured logging + request ID correlation
│   │   │   ├── exceptions.py         # Domain exceptions -> HTTP error envelope
│   │   │   ├── security.py           # Pairing codes, opaque tokens, SHA-256 hashing
│   │   │   └── paths.py              # Safe data/media path resolution (no traversal)
│   │   ├── db/
│   │   │   ├── base.py               # DeclarativeBase + naming conventions
│   │   │   ├── session.py            # Engine, WAL/FK pragmas, SessionLocal
│   │   │   └── seed.py               # Idempotent default categories & colors seed
│   │   ├── models/                   # SQLAlchemy 2.0 ORM models
│   │   │   ├── item.py               # ClothingItem, ItemAttribute
│   │   │   ├── image.py              # ItemImage
│   │   │   ├── taxonomy.py           # Category, Color, ItemColor, Tag, ItemTag, StorageLocation
│   │   │   ├── purchase.py           # PurchaseRecord
│   │   │   ├── availability.py       # AvailabilityEvent
│   │   │   ├── device.py             # ClientDevice, AppSetting
│   │   │   └── ai.py                 # Future optional: AIJob, AISuggestion
│   │   ├── schemas/                  # Pydantic v2 request/response DTOs
│   │   ├── repositories/             # Data access, dynamic filters, FTS5 search
│   │   ├── services/
│   │   │   ├── item_service.py
│   │   │   ├── media_service.py      # Validation, atomic save, Pillow derivation
│   │   │   ├── taxonomy_service.py
│   │   │   ├── purchase_service.py
│   │   │   ├── availability_service.py
│   │   │   ├── pairing_service.py
│   │   │   └── system_service.py     # Health, stats, SQLite backup, integrity check
│   │   ├── storage/
│   │   │   ├── base.py               # StorageBackend protocol
│   │   │   └── local.py              # LocalDiskStorage (atomic write/move/delete)
│   │   ├── workers/
│   │   │   └── task_runner.py        # Lightweight local background pool
│   │   ├── ai/                       # Future optional AI integration layer
│   │   │   ├── base.py               # AIProvider protocol & result DTOs
│   │   │   ├── disabled.py           # Default no-op provider (MVP)
│   │   │   ├── ollama_provider.py    # Placeholder/future local Ollama adapter
│   │   │   └── groq_provider.py      # Placeholder/future optional Groq adapter
│   │   └── api/
│   │       ├── deps.py               # DI providers (db, auth, settings, storage)
│   │       ├── router.py             # Aggregates versioned routers
│   │       └── v1/
│   │           ├── health.py
│   │           ├── auth.py
│   │           ├── items.py
│   │           ├── images.py
│   │           ├── taxonomy.py
│   │           ├── system.py
│   │           └── ai.py             # Reserved stub returning 501 when disabled
│   └── tests/
│       ├── conftest.py               # Temp SQLite + temp media dir fixtures
│       ├── unit/
│       └── integration/
│
├── mobile/                           # React Native + Expo + TS + NativeWind (npm)
│   ├── package.json
│   ├── package-lock.json
│   ├── app.json
│   ├── tsconfig.json
│   ├── tailwind.config.js
│   ├── global.css
│   ├── app/                          # Expo Router screens
│   │   ├── _layout.tsx               # Root providers, theme, auth/server gate
│   │   ├── connect.tsx               # Laptop pairing (QR scan / manual URL + code)
│   │   ├── (tabs)/
│   │   │   ├── _layout.tsx
│   │   │   ├── index.tsx             # Wardrobe grid (thumbnails + quick filters)
│   │   │   ├── search.tsx            # Full-text search + multi-facet filter sheet
│   │   │   ├── add.tsx               # Quick camera / gallery add entry
│   │   │   └── settings.tsx          # Server status, paired devices, defaults, backup
│   │   └── items/
│   │       ├── [id].tsx              # Detail, gallery, purchase, availability history
│   │       ├── edit/[id].tsx         # Edit item form
│   │       └── new.tsx               # Full add-item flow
│   ├── src/
│   │   ├── api/                      # HTTP client, auth header, retries, error mapping
│   │   ├── features/
│   │   │   ├── items/                # Cards, forms, detail sections, hooks
│   │   │   ├── capture/              # Camera permissions, capture, preview, upload
│   │   │   ├── search/               # Filter chips, sort picker, saved query state
│   │   │   ├── taxonomy/             # Category tree, color swatches, tag & location pickers
│   │   │   ├── purchases/            # Purchase info form & currency formatting
│   │   │   ├── availability/         # Status selector & timeline view
│   │   │   └── settings/             # Connection diagnostics & server info
│   │   ├── components/               # Shared NativeWind UI primitives
│   │   ├── hooks/                    # Shared hooks (connectivity, debounce, etc.)
│   │   ├── storage/                  # SecureStore (token) + local draft/upload queue
│   │   ├── types/                    # Domain & API types (future: OpenAPI generated)
│   │   └── utils/                    # Formatting, validation, MIME/file helpers
│   └── assets/
│
└── web/                              # Reserved for future desktop/web dashboard
    └── README.md                     # (To be created when web phase starts)
```

---

## 6. Main Application Modules

### Backend Modules
| Module | Responsibility | Key Interfaces |
| --- | --- | --- |
| **Core & Config** | Environment settings, path safety, logging with `request_id`, error normalization. | `Settings`, `DomainError`, `resolve_safe_path()` |
| **Auth / Pairing** | Protects laptop data on shared Wi-Fi using one-time pairing codes and hashed opaque bearer tokens. | `PairingService`, `require_device_auth` dependency |
| **Catalogue (Items)** | CRUD lifecycle, soft-delete/restore, favorites, archiving, flexible `item_attributes`. | `ItemService`, `ItemRepository` |
| **Media Pipeline** | Multipart upload streaming, magic-byte validation, SHA-256 hashing, atomic disk write, EXIF transpose, Pillow thumbnail/medium WebP generation, safe deletion & orphan reconciliation. | `MediaService`, `LocalDiskStorage`, `TaskRunner` |
| **Taxonomy** | Hierarchical categories, canonical colors, typed tags, storage locations, brand autocomplete. | `TaxonomyService`, `TaxonomyRepository` |
| **Search & Filter** | Combined SQLite FTS5 query + structured facet filters + sorting + pagination. | `ItemRepository.search()` |
| **Purchase Tracking** | Optional 1:1 purchase records stored in integer minor units + ISO-4217 currency. | `PurchaseService` |
| **Availability Tracking** | Atomic status updates that append an immutable `availability_events` audit entry. | `AvailabilityService` |
| **System & Backup** | Health/info endpoint, wardrobe summary stats, SQLite online `.backup()` snapshots, integrity checks. | `SystemService` |
| **AI Port (Future)** | Pluggable interface returning disabled status in MVP; future Ollama/Groq async suggestion workflow. | `AIProvider`, `DisabledAIProvider` |

### Mobile Modules
| Module | Responsibility |
| --- | --- |
| **Server Connection & Pairing** | Stores laptop base URL and bearer token (`expo-secure-store`), tests `/api/v1/health`, handles QR/manual pairing. |
| **API Client Layer** | Typed wrapper over `fetch`, attaches `Authorization` and `Idempotency-Key`, normalizes error envelopes, handles timeouts. |
| **Capture & Upload** | Camera & gallery permissions (`expo-camera` / `expo-image-picker`), optional local preview/crop, multipart upload with progress & retry queue for transient Wi-Fi drops. |
| **Wardrobe Browser** | Virtualized grid (`FlatList`/`FlashList`) loading `thumb` WebP variants with pull-to-refresh and pagination. |
| **Search & Multi-Facet Filter** | Debounced full-text search combined with category, color, tag, location, availability, and brand filter sheets. |
| **Item Detail & Management** | Full gallery (`medium` + pinch/zoom `original`), metadata editor, purchase record editor, availability status switcher & history timeline, delete/restore. |
| **Local Draft Queue (Lightweight)** | Persists unsent metadata/image upload jobs locally so switching apps or losing Wi-Fi momentarily does not lose a newly captured item. |

---

## 7. Frontend / Backend Communication

### 7.1 Transport & Network Topology
- **Primary mode (MVP):** Direct HTTP REST over the home LAN (e.g., `http://192.168.1.42:8000/api/v1`). The FastAPI server binds to `0.0.0.0:8000` (configurable via `WARDROBEOS_HOST` / `WARDROBEOS_PORT`).
- **Optional remote mode (Zero-code future upgrade):** Private mesh VPN such as **Tailscale** or **WireGuard** between phone and laptop — no port forwarding or cloud relay needed.
- **Discovery:**
  - MVP: QR code / manual entry printed by the laptop backend CLI (`base_url` + one-time `pairing_code`).
  - Optional enhancement: mDNS/Zeroconf (`wardrobeos.local`) discovery on the home LAN (fallback to manual/QR always retained because Android/Windows mDNS can be flaky).

### 7.2 Pairing & Authentication Flow

```mermaid
sequenceDiagram
    actor User
    participant Laptop as Laptop Backend
    participant Phone as Mobile App

    User->>Laptop: Run pairing command / view QR
    Laptop-->>User: Displays URL + short-lived pairing code (e.g., 5 min TTL)
    User->>Phone: Scan QR or enter URL + code
    Phone->>Laptop: POST /api/v1/auth/pair { code, device_name, platform }
    Laptop->>Laptop: Verify code (single-use, unexpired), create client_devices row
    Laptop-->>Phone: 201 { device_id, access_token }
    Phone->>Phone: Store URL + token in SecureStore
    Phone->>Laptop: GET /api/v1/items (Authorization: Bearer <token>)
    Laptop-->>Phone: 200 Paginated wardrobe items
```

### 7.3 Photo Capture & Atomic Upload Flow

```mermaid
sequenceDiagram
    actor User
    participant Phone as Mobile App
    participant API as FastAPI Backend
    participant Disk as Laptop Filesystem
    participant DB as SQLite DB
    participant Worker as Background Runner

    User->>Phone: Capture photo & fill item details
    Phone->>API: POST /api/v1/items (Idempotency-Key)
    API->>DB: Insert clothing_items (+ optional purchase, colors, tags)
    DB-->>API: item_id
    API-->>Phone: 201 Item JSON
    Phone->>API: POST /api/v1/items/{id}/images (multipart/form-data + Idempotency-Key)
    API->>Disk: Stream bytes to media/tmp/<tmp_id>, compute SHA-256
    API->>API: Validate magic bytes & image dimensions (Pillow)
    API->>Disk: Atomic move to media/originals/YYYY/MM/<image_id>.<ext>
    API->>DB: Insert item_images (processing_status = "pending")
    API->>Worker: Enqueue thumbnail & medium generation
    API-->>Phone: 202 / 201 Image metadata (fallback URL or ready status)
    Worker->>Disk: EXIF transpose & write derived thumb/medium WebP
    Worker->>DB: Update item_images (processing_status = "ready", paths, dims)
```

> **Design Note:** For small single-photo uploads, generating `thumb` synchronously (typically < 150 ms in Pillow) and `medium` asynchronously (or both synchronously within the upload request for MVP simplicity) prevents blank thumbnail flicker on mobile immediately after upload. We will benchmark this in Milestone 3 and keep the `processing_status` column regardless so background processing remains seamless.

### 7.4 Authenticated Media Serving
- **Mobile (`React Native <Image>`):** Sends `Authorization: Bearer <token>` header when fetching `/api/v1/media/{image_id}/{variant}`.
- **Future Web Dashboard (`<img src>`):** Cannot attach custom `Authorization` headers to standard `<img>` tags. The API therefore reserves support for short-lived HMAC-signed query tokens (`?sig=...&exp=...`) or `HttpOnly` SameSite session cookies issued for web clients — documented in [API_DESIGN.md](./API_DESIGN.md).
- **Caching:** Media variants are immutable per `image_id`, so responses include `ETag` and `Cache-Control: private, max-age=31536000, immutable`.

### 7.5 Contract Sharing & Future Web Dashboard
- FastAPI auto-generates `/openapi.json` (OpenAPI 3.1) strictly from Pydantic v2 models.
- Both `mobile/` and future `web/` can generate TypeScript request/response interfaces from `/openapi.json` (e.g., `openapi-typescript`), guaranteeing zero drift between backend and clients.
- CORS middleware is disabled/strict by default and enabled via an explicit allow-list (`WARDROBEOS_CORS_ORIGINS`) when the web dashboard runs locally.

---

## 8. Potential Technical Challenges & Mitigations

| # | Challenge | Impact | Mitigation |
| --- | --- | --- | --- |
| 1 | **LAN networking & Windows Firewall** | Phone cannot reach `laptop:8000`; DHCP changes laptop IP address. | Bind to `0.0.0.0:8000`, document Windows Firewall inbound TCP rule for Private networks only, print current LAN IP(s) on startup, support changing server URL in mobile settings without losing data or re-pairing if server ID matches. Recommend DHCP reservation or Tailscale later. |
| 2 | **iOS ATS & Android Cleartext HTTP** | Mobile OS blocks plain `http://192.168.x.x` requests in release/preview builds. | Configure Expo `app.json` (`NSAllowsLocalNetworking` / Android `networkSecurityConfig` for local RFC1918 subnets) during Milestone 0; document optional local TLS (e.g., `mkcert` / Tailscale HTTPS) for stricter deployments. |
| 3 | **HEIC/HEIF photos & EXIF rotation** | iPhones capture `.heic`; raw camera photos appear rotated 90°/270° if EXIF orientation is ignored. | Always apply `ImageOps.exif_transpose()` before generating thumbnails/previews; support `pillow-heif` optionally (with clear fallback to JPEG conversion in `expo-image-picker` if a wheel isn't available on the host Python version). |
| 4 | **DB ↔ filesystem consistency (orphans / crashes)** | Crash mid-upload or mid-delete leaves orphan files or dangling DB rows pointing to missing files. | Stage uploads in `media/tmp/`, move atomically into `media/originals/`, then commit DB row. On failure in DB commit, unlink the moved file. On hard delete, delete DB row first (or mark deleted), then unlink files in a cleanup step. Provide a periodic CLI reconciliation check (`verify-media`). |
| 5 | **Duplicate items/photos on flaky Wi-Fi** | Mobile retries a timed-out `POST` that actually succeeded on the laptop. | Require/honor `Idempotency-Key` header on creation & upload endpoints; track SHA-256 hash on images to optionally warn about exact duplicate photos. |
| 6 | **SQLite concurrency & lock contention** | Simultaneous mobile uploads + background thumbnail update + browse queries raise `database is locked`. | Enable `WAL` mode, set `PRAGMA busy_timeout = 5000`, keep transactions short (never run Pillow resizing inside an open DB write transaction), and use SQLite's online backup API rather than raw file copying while the server is running. |
| 7 | **Python 3.14, Poetry & Node 24 compatibility** | Prebuilt wheels (especially `pillow-heif`, `pydantic-core`, or future AI libs) or Expo SDK tools may lag bleeding-edge runtimes. | Validate dependency install in Milestone 0 before feature coding. Pin Python `>=3.12,<3.15` in `pyproject.toml` (recommend `3.12`/`3.13` venv if any wheel fails) and verify Expo SDK against Node 24 (fallback to Node 22 LTS if needed). |
| 8 | **Large photo payloads & memory spikes** | Modern phone photos are 5–15 MB raw; loading many simultaneously crashes mobile grids or spikes backend RAM. | Enforce configurable upload size limit (e.g., 25 MB), stream uploads in chunks directly to disk, enforce Pillow pixel-count safety limit (decompression bomb protection), and serve ~320px WebP thumbnails to mobile grids. |
| 9 | **Laptop asleep / offline** | Mobile app cannot fetch or save items while the laptop is closed or away from home. | Mobile gracefully shows "Laptop unreachable" status, keeps read-only cached metadata/thumbnails viewable where cached, and persists new unsent drafts/uploads in a local retry queue until connection returns. |
| 10 | **Future AI latency, hallucination & privacy** | Ollama vision models can take seconds per photo; Groq sends data off-device. | Keep AI strictly opt-in, disabled by default, executed asynchronously via `ai_jobs`, clearly disclose when a cloud provider (Groq) would receive images/text, and require explicit user approval for `ai_suggestions`. |

---

## 9. Security & Privacy Posture

- **Zero external egress by default:** Backend makes no outbound network calls in MVP.
- **No unauthenticated LAN writes:** All routes except `/api/v1/health` and `/api/v1/auth/pair` require a valid paired device bearer token stored hashed (SHA-256) in SQLite.
- **Path traversal protection:** Client-supplied filenames are never used as disk paths. Server generates UUID filenames and verifies all resolved paths stay within `WARDROBEOS_DATA_DIR/media/`.
- **Safe file validation:** Uploads validate magic bytes via Pillow (`Image.open().verify()`), reject non-image MIME types and SVGs (XSS risk in future web clients), and strip nothing from originals while re-encoding derived WebPs cleanly (stripping GPS/EXIF metadata from thumbnails/previews).
- **Backup safety:** Sensitive backup/export files stay strictly on user-controlled local storage.

---

## 10. Future Extensibility Strategy

### 10.1 Optional AI Integration (Ollama & Groq)
```text
ItemService / AIService
        │
        ▼
AIProvider (Protocol)
  ├── DisabledAIProvider   (MVP default — zero deps, returns disabled)
  ├── OllamaAIProvider     (Future — local HTTP to localhost:11434)
  └── GroqAIProvider       (Future — opt-in API key via env var)
```
Planned capabilities when enabled:
- Vision-assisted attribute/category/color/material suggestion from an item's `medium` image (reduces bandwidth & preserves original privacy).
- Natural-language wardrobe search translation into structured filters.
- Outfit pairing suggestions using wardrobe items + season/occasion/availability (`available` only!).

### 10.2 Future Desktop / Web Dashboard (`web/`)
- Runs as a static/local SPA (e.g., React + Vite + TypeScript + Tailwind) served locally or by FastAPI static mount in production.
- Reuses the exact `/api/v1` REST API, FTS5 search, taxonomy, stats, and backup endpoints.
- Adds desktop-strength workflows later: bulk CSV/JSON import, batch tagging, side-by-side duplicate cleanup, wardrobe cost analytics, and drag-and-drop photo organization.
