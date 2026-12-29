# WardrobeOS Product and Engineering Roadmap

This is the pinned roadmap for turning WardrobeOS from a local-first prototype into a
sellable, scalable product. Each phase must leave the previous phase working.

## Phase 1 — Reliable wardrobe product (current)

Goal: a user can build a trustworthy wardrobe, generate useful looks, save them, and
give feedback without losing data.

Exit criteria:

- Photo upload, AI analysis, review/edit, and manual item editing work reliably.
- Indian ethnic and international clothing use a grounded taxonomy.
- Outfit suggestions are asynchronous, validated, explainable, and saveable.
- Users can rate saved outfits; feedback is stored for future ranking.
- Failed uploads and AI jobs can be retried safely without duplicate items.
- API contracts, migrations, tests, setup docs, and a demo flow are documented.

## Phase 2 — Secure multi-user SaaS foundation

Goal: isolate users and prepare for paid accounts.

- Authentication, sessions, password reset, and device management.
- `user_id` ownership on every user-owned table and authorization at repository boundaries.
- Usage quotas, subscription state, billing webhooks, and account deletion/export.
- PostgreSQL production profile, object storage, signed media URLs, and backups.

## Phase 3 — Recommendation quality and personalization

Goal: make suggestions noticeably better than generic prompting.

- Normalize events into structured style constraints.
- Candidate retrieval and deterministic compatibility scoring before the LLM.
- User preference profile built from saved outfits and feedback.
- Offline evaluation dataset and regression suite for recommendation quality.
- Model/provider fallback and prompt/model version tracking.

## Phase 4 — Scale and operational maturity

Goal: serve 10,000+ users predictably.

- Stateless horizontally scalable API containers.
- Redis-backed queue/cache, independently scaled AI workers, and CDN image delivery.
- Database indexes, connection pooling, rate limits, idempotency keys, and load tests.
- Metrics, traces, structured logs, alerting, SLOs, and disaster recovery drills.

## Phase 5 — Paid product growth

Goal: convert useful workflows into recurring revenue.

- Free and paid plans with transparent AI/storage limits.
- Packing lists, calendar events, shopping-gap recommendations, sharing, and exports.
- Product analytics, onboarding experiments, retention work, and support tooling.

## Phase gates

Every phase is accepted only when the previous phase's tests pass, migrations are
repeatable, API contracts are documented, and the main user flow has been manually
verified on a clean environment.
