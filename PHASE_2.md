# Phase 2 — SaaS foundation

Phase 2 adds the first account and session boundary while preserving the local-first development
workflow used in Phase 1.

## Included in this branch

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- PBKDF2-SHA256 password hashing with per-account salts.
- Opaque bearer tokens stored only as SHA-256 hashes in the database.
- Session expiry controlled by `WARDROBEOS_AUTH_SESSION_TTL_HOURS`.
- Account-aware owner keys for saved outfits and feedback.
- Account-scoped AI jobs with a configurable daily free-plan quota.
- `WARDROBEOS_AUTH_REQUIRED=false` by default so local/Ollama testing remains unchanged.

## Test account flow

Apply the migration:

```bash
cd backend
poetry run alembic upgrade head
```

Register:

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"a-strong-password"}'
```

Use the returned token:

```bash
curl http://localhost:8000/api/v1/auth/me \
  -H 'Authorization: Bearer <access_token>'
```

To require bearer tokens for the account-aware endpoints and AI job operations, set this in
`backend/.env` and restart the API:

```env
WARDROBEOS_AUTH_REQUIRED=true
```

## Phase 2 boundary

This branch establishes authentication, account-scoped saved-outfit data, and account-scoped AI
jobs. The next Phase 2 slice must add required `user_id` ownership to clothing items, images, and
dashboard queries before exposing the service to multiple real users. Until that slice is
complete, keep the backend on a private network and treat `AUTH_REQUIRED` as an authentication
foundation rather than a complete production authorization system.

The implementation deliberately uses a provider-independent session contract so a future web
client, mobile client, or external identity provider can be added without changing wardrobe
domain APIs.
