# WardrobeOS

**WardrobeOS** is a local-first, privacy-respecting personal digital wardrobe management system. Catalogue your physical clothing collection, capture photos from your phone, organize items with categories and rich attributes, track purchases and availability, and browse everything from a fast mobile interface — with **your laptop as the single source of truth**, zero mandatory cloud services, and zero paid APIs.

> **Project Status:** Milestone 7 Complete (Engineering Audit & Stabilization) — Backend (FastAPI + SQLAlchemy 2.0 + SQLite + Alembic + Pillow), per-item local image storage, storage integrity CLI, Expo/NativeWind mobile app with full live CRUD and image capture/management, and 27 passing automated backend tests. See [ENGINEERING_AUDIT.md](./ENGINEERING_AUDIT.md).

---

## Core Principles

- **Local-First & Private:** All wardrobe metadata lives in a SQLite database on your laptop. Original clothing photographs are stored directly on your laptop filesystem.
- **Works Offline-of-the-Cloud (Zero Mandatory AI):** Every core feature — cataloguing, photo capture, categorization, search, filtering, purchase tracking, and availability tracking — works with no internet connection, no cloud account, and no AI models running.
- **Future-Ready AI (Optional):** Designed around a provider-agnostic adapter layer so local models (**Ollama**) or optional cloud inference (**Groq**) can be plugged in later for auto-tagging, attribute extraction, and outfit suggestions without touching core domain code.
- **Multi-Client Ready:** The FastAPI backend exposes a versioned, OpenAPI-documented REST API (`/api/v1`) that serves the React Native mobile app today and a future desktop/web dashboard without backend rewrites.

---

## Key Capabilities

| Capability | Description |
| --- | --- |
| **Catalogue Items** | Create, edit, archive, soft-delete, restore, and permanently delete clothing items. |
| **Photo Capture & Upload** | Capture directly with the mobile camera or pick from the device gallery; originals are preserved on disk alongside Pillow-generated thumbnails and medium previews. |
| **Categorization & Taxonomy** | Hierarchical categories (e.g., *Tops → Shirts*), canonical colors with hex swatches, storage locations, and typed tags (*occasion*, *season*, *style*, *material*, *custom*). |
| **Rich Attributes** | Store standard fields (brand, size, fit, pattern, condition) plus flexible per-item key/value attributes (e.g., inseam, collar type, fabric weight). |
| **Search & Filter** | Full-text search (SQLite FTS5) combined with multi-facet filtering, favorites, sorting, and pagination. |
| **Purchase Tracking** | Optional purchase record per item with date, store, price (minor currency units + ISO-4217 code), order reference, warranty, and return deadline. |
| **Availability Tracking** | Track live item status (`available`, `in_use`, `laundry`, `dry_cleaning`, `repair`, `lent_out`, `stored`, `missing`, `retired`) with an append-only status history log. |

---

## Technology Stack

### Mobile Application (`mobile/`)
- **React Native** + **Expo** (TypeScript)
- **NativeWind** (Tailwind CSS styling for React Native)
- **npm** for package management

### Backend Server (`backend/`)
- **Python** + **FastAPI**
- **SQLAlchemy 2.0** (ORM + explicit transaction management)
- **Pydantic v2** (validation & OpenAPI DTOs)
- **SQLite** (WAL mode + FTS5 full-text search)
- **Pillow** (image validation, EXIF normalization, thumbnail/preview generation)
- **Alembic** (database migrations — planned with backend scaffold)
- **Poetry** for package management

### Future (Reserved, Not Required for MVP)
- **Web / Desktop Dashboard (`web/`):** Browser-based client consuming the same `/api/v1` REST API.
- **AI Providers (`backend/app/ai/`):** Optional adapters for **Ollama** (local) and **Groq** (optional API).

---

## Documentation Map

| Document | Purpose |
| --- | --- |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | System overview, workspace analysis, directory structure, application modules, communication flows, security/pairing, future AI & web extensibility, and technical challenges. |
| [DATABASE_DESIGN.md](./DATABASE_DESIGN.md) | Complete SQLite schema, ER diagram, entity definitions, indexes, FTS5 search, constraints, migrations, filesystem storage pairing, and backup strategy. |
| [API_DESIGN.md](./API_DESIGN.md) | Versioned `/api/v1` REST contract, endpoints, error envelope, image upload/serving, and reserved AI/pairing design. |
| [DEVELOPMENT_ROADMAP.md](./DEVELOPMENT_ROADMAP.md) | Phased milestones, deliverables, exit criteria, dependencies, risks, and review gates. |
| [ENGINEERING_AUDIT.md](./ENGINEERING_AUDIT.md) | Milestone 7 engineering audit findings, severity ratings, implemented fixes, security review, and verification results. |

---

## Workspace & Environment Baseline

Observed on **2026-12-20** in `c:\Projects\WardrobeOS`:

| Item | Current State | Notes |
| --- | --- | --- |
| Workspace directory | Empty (no source files) | Ready for clean greenfield structure. |
| Git repository | Not initialized | Initialize with `git init` and add `.gitignore` during Milestone 0. |
| Python | `3.14.3` (`C:\Python314\python.exe`) | Verify wheel compatibility for FastAPI/Pydantic/Pillow/Alembic (and any future HEIF/AI packages); consider Python `3.12` or `3.13` if third-party wheels lag on `3.14`. |
| Poetry | Not installed / not on `PATH` | Install Poetry before scaffolding `backend/`. |
| Node.js / npm | Node `v24.14.0`, npm `11.9.0` | Confirm Expo SDK compatibility with Node 24 during Milestone 0 (or pin Node 20/22 LTS if required by the selected Expo SDK). |
| Git | `2.53.0.windows.2` | Ready. |

---

## Backend Setup & Execution (Milestone 1)

### Prerequisites
- **Python** `3.12+` (verified with `3.14.3` on Windows)
- **Poetry** (`python -m pip install --user poetry` if not already installed)

### 1. Install Dependencies
```powershell
cd backend
poetry install
```
> If `poetry` is not on your `PATH`, invoke it via `python -m poetry` instead.

### 2. Configure Environment (Optional)
Copy the example environment file to customize paths, ports, logging, or CORS:
```powershell
Copy-Item .env.example .env
```
By default (without `.env`):
- **Database:** `<repo-root>/data/wardrobe.db` (configurable via `WARDROBEOS_DATA_DIR` or `WARDROBEOS_DATABASE_URL`)
- **Media storage:** `<repo-root>/data/media/` (`originals/`, `derived/thumb/`, `derived/medium/`, `tmp/`) — stored on the local filesystem outside SQLite
- **Server:** `http://0.0.0.0:8000` (API prefix `/api/v1`)

### 3. Run the Backend Server
```powershell
cd backend
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- **Health check:** `GET http://localhost:8000/api/v1/health`
- **Interactive OpenAPI docs:** `http://localhost:8000/docs`

### 4. Run Tests, Linter & Storage Integrity Check
```powershell
cd backend
poetry run pytest
poetry run ruff check app tests alembic/env.py
poetry run python -m app.services.storage_integrity
```

### 6. Run the local AI worker (V1)

Install Ollama separately and pull the configured models, for example:

```powershell
ollama pull qwen3-vl:4b
ollama pull qwen3:8b
```

Run database migrations before starting the services:

```powershell
cd backend
poetry run alembic upgrade head
```

Use two terminals after Ollama is running:

```powershell
# Terminal 1: API
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: durable AI worker
poetry run python -m app.jobs.worker
```

The V1 AI flow is:

1. `POST /api/v1/ai/clothing-analysis` uploads a photo and creates a durable job.
2. The worker sends the photo to Ollama and validates the structured JSON result.
3. `GET /api/v1/ai/jobs/{job_id}` returns queued, running, succeeded, or failed status.
4. `POST /api/v1/ai/clothing-analysis/{job_id}/apply` applies the reviewed result to the wardrobe.

AI results are suggestions first. The user must approve them before a clothing item is created.

### 5. Mobile App Setup (Milestone 4)
```powershell
cd mobile
npm install
npx expo start
```
To connect a physical phone to your laptop backend:
1. Ensure both devices are on the **same local Wi-Fi network**.
2. Start the backend on your laptop bound to `0.0.0.0:8000` (see step 3 above).
3. Find your laptop's LAN IPv4 address (`ipconfig` on Windows, e.g. `192.168.1.42`).
4. In the WardrobeOS mobile app, open **Settings**, enter `http://192.168.1.42:8000`, and tap **Save & Test**. (Do not use `localhost` on a physical phone.)

Type-check the mobile app:
```powershell
cd mobile
npx tsc --noEmit
```

---

## Review Checklist Before Implementation

Please review the linked documents and confirm:

1. **Storage & data directory location:** Confirm default data path outside the repo (or `./data/` gitignored in dev).
2. **Pairing & local auth:** Confirm one-time QR/code pairing with bearer token stored securely on mobile.
3. **Database schema:** Confirm entities, taxonomy model (hierarchical categories + unified typed tags + canonical colors + flexible item attributes), and soft-delete semantics.
4. **Python & Node versions:** Confirm whether to install Poetry on Python 3.14 or pin Python 3.12/3.13 alongside Node LTS.
5. **Default currency & image limits:** Confirm default currency (e.g., `INR`) and upload size/format rules.
