# WardrobeOS

WardrobeOS is a privacy-first digital wardrobe. Users photograph clothing, review AI
classification, organize a wardrobe, and generate explainable outfits for occasions such as
weddings, work, travel, and dates.

The project is currently in **Phase 1**: a reliable local-first product with an asynchronous
AI workflow, grounded clothing taxonomy, outfit validation, saved outfits, and feedback capture.
The long-term direction is an open-source self-hosted application plus a managed SaaS version.

## What works today

- React Native + Expo mobile application.
- FastAPI + SQLAlchemy backend with versioned `/api/v1` endpoints.
- Local SQLite database with repeatable Alembic migrations.
- Clothing CRUD, taxonomy, search/filtering, availability, purchase metadata, and images.
- Image validation plus original, medium, and thumbnail storage.
- Ollama-powered clothing photo analysis through durable background jobs.
- User review/edit before an AI result becomes a wardrobe item.
- Indian ethnic taxonomy including kurtas, sherwanis, Nehru jackets, waistcoats, bandhgalas,
  ethnic jackets, traditional vests, and ethnic sets.
- Outfit suggestions generated asynchronously from available wardrobe items.
- Pydantic validation and backend rules that reject invented IDs, duplicates, and incompatible
  combinations.
- Save and rate outfit suggestions for future personalization.

## Product roadmap

The pinned product and engineering plan is in [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md).

- **Phase 1:** reliable wardrobe product — current.
- **Phase 2:** authentication, multi-user ownership, quotas, billing, PostgreSQL, and object
  storage.
- **Phase 3:** candidate retrieval, personalization, evaluation datasets, and better ranking.
- **Phase 4:** independently scalable APIs/workers, CDN delivery, observability, and 10,000+
  user load testing.
- **Phase 5:** paid product growth, sharing, packing lists, calendar workflows, and shopping-gap
  recommendations.

## Architecture

```text
Mobile app
   ↓ REST / JSON / multipart
FastAPI API
   ├── SQLite + Alembic migrations
   ├── Local media storage
   └── Durable AI job table
          ↓
     AI worker → Ollama vision/text models
```

The API never waits for Ollama during a request. It creates a job, the worker processes it, and
the mobile app polls the job status. AI produces a reviewable suggestion; the existing wardrobe
services remain the source of truth.

The Phase 1 saved-outfit contract already has an `owner_key` boundary. Phase 2 will replace this
with authenticated `user_id` ownership without redesigning the outfit API.

## Repository layout

```text
backend/       FastAPI application, models, services, jobs, migrations, and tests
mobile/        React Native / Expo application
data/          Local development database and media (ignored runtime data)
PRODUCT_ROADMAP.md
PHASE_2.md
ARCHITECTURE.md
API_DESIGN.md
DATABASE_DESIGN.md
ENGINEERING_AUDIT.md
```

## Backend setup

Requirements: Python 3.12–3.14 and Poetry.

```bash
cd backend
poetry install
cp .env.example .env
poetry run alembic upgrade head
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The API is available at `http://localhost:8000`. OpenAPI documentation is at
`http://localhost:8000/docs`, and the health endpoint is `/api/v1/health`.

Run the durable AI worker in a second terminal:

```bash
cd backend
poetry run python -m app.jobs.worker
```

For local AI, install Ollama and pull the configured models:

```bash
ollama pull qwen2.5vl:3b
ollama pull llama3.2:3b
ollama serve
```

If Ollama runs on another machine, set `WARDROBEOS_OLLAMA_BASE_URL` in `backend/.env` to its
private LAN address. The backend can run with AI disabled; core wardrobe CRUD remains available.

## Mobile setup

Requirements: Node.js and npm.

```bash
cd mobile
npm install
npx expo start
```

Set the backend URL from the mobile Settings screen. A physical device and laptop must be on the
same network when the backend binds to the laptop's LAN address.

## Testing and quality checks

```bash
cd backend
poetry run pytest
poetry run ruff check app tests alembic/env.py
poetry run python -m app.services.storage_integrity
```

The AI tests mock the provider boundary and do not require Ollama. The main Phase 1 flow to
manually verify is:

1. Add a clothing photo.
2. Run **Categorize with AI**.
3. Edit the detected result and apply it.
4. Generate an outfit for an occasion.
5. Save the outfit and submit feedback.
6. Restart the API/worker and confirm the saved wardrobe remains available.

## API highlights

- `GET/POST/PATCH/PUT/DELETE /api/v1/clothing`
- `GET /api/v1/categories`, `/brands`, `/seasons`, `/occasions`
- `POST /api/v1/ai/clothing-analysis`
- `GET /api/v1/ai/jobs/{job_id}`
- `POST /api/v1/ai/clothing-analysis/{job_id}/apply`
- `POST /api/v1/ai/outfit-suggestions`
- `POST /api/v1/outfits`
- `GET /api/v1/outfits`
- `POST /api/v1/outfits/{outfit_id}/feedback`

FastAPI's generated OpenAPI document at `/openapi.json` is the runtime contract.

## Privacy and current limitations

Phase 1 is local-first and does not yet provide account authentication. Do not expose the backend
to the public internet. Phase 2 will add authenticated ownership, signed media access, quotas,
billing, PostgreSQL, cloud object storage, account deletion, and export.

The current outfit workflow sends a snapshot of available wardrobe metadata to the AI worker.
Phase 3 will add candidate retrieval and deterministic scoring so large wardrobes send only the
most relevant candidates to the model.

## Contributing

Keep changes vertical and testable. Add or update an Alembic migration for schema changes, add
backend tests for API/workflow behavior, keep AI output behind Pydantic schemas, and update
`PRODUCT_ROADMAP.md` when a phase gate changes.
