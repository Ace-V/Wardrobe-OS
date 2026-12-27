# WardrobeOS AI Vertical — V1

This document explains the boundary between the AI vertical and the existing wardrobe system.

## Responsibility boundary

The AI vertical owns:

- Ollama communication
- Prompt and structured-output validation
- Durable AI jobs and the worker
- Clothing photo analysis
- Confidence and warning metadata
- Applying a user-approved AI suggestion through existing services

The existing wardrobe system owns:

- Clothing and image database models
- Taxonomy and references
- Clothing CRUD
- Local media storage
- Mobile wardrobe screens

The AI worker never writes a canonical clothing item directly. It writes a suggestion to an
`ai_jobs` row. The user approval endpoint then calls the existing `ClothingService`.

## Local architecture

```text
Mobile -> FastAPI -> ai_jobs table -> worker -> Ollama
                    \
                     -> status/result -> user review -> ClothingService
```

The SQLite queue is intentional for V1. It avoids introducing Redis or Celery while keeping jobs
durable across API restarts. The API and worker should run as separate processes.

## API contract

```text
POST /api/v1/ai/clothing-analysis
GET  /api/v1/ai/jobs/{job_id}
POST /api/v1/ai/jobs/{job_id}/cancel
POST /api/v1/ai/clothing-analysis/{job_id}/apply
```

The upload endpoint accepts `multipart/form-data` with a `file` field and returns `202 Accepted`
with a job ID. The apply endpoint accepts an optional `overrides_json` form field, for example:

```json
{"name":"My navy shirt","fabric":"cotton"}
```

## Failure behavior

- Temporary Ollama failures are retried with backoff.
- Failed jobs remain visible with an error message.
- AI can be disabled with `WARDROBEOS_AI_ENABLED=false`.
- Low-confidence results are returned with confidence values and warnings.
- The user can always use the manual clothing flow.
