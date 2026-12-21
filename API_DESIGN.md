# WardrobeOS — REST API Design

> **Status:** Implemented through Milestone 7 (`/api/v1` live; pairing/auth proposed)  
> **Base Path:** `/api/v1`  
> **Format:** JSON (UTF-8) + `multipart/form-data` for image uploads  
> **Contract Source of Truth:** FastAPI OpenAPI 3.1 (`/openapi.json`)  
> **Last Updated:** 2026-12-20

> **Implemented Route Summary (Milestones 3–7):** Active endpoints include `/api/v1/health`, `/api/v1/clothing` (full CRUD + search/filter/sort/pagination), `/api/v1/categories`, `/api/v1/brands`, `/api/v1/seasons`, `/api/v1/occasions`, `/api/v1/clothing/{item_id}/images` (`POST`, `GET`, `PATCH`, `PUT` replace, `DELETE`), `/api/v1/media/{image_id}/{original|thumb}` (`Cache-Control: private, max-age=3600, must-revalidate`, `X-Content-Type-Options: nosniff`), and `/api/v1/dashboard/summary`. Device-pairing authentication below remains a proposed hardening step documented in [ENGINEERING_AUDIT.md](./ENGINEERING_AUDIT.md).

---

## 1. Conventions

### 1.1 Authentication
- All endpoints **except** `GET /api/v1/health` and `POST /api/v1/auth/pair` require:
  ```http
  Authorization: Bearer <opaque-device-token>
  ```
- Tokens are issued once per paired device and stored SHA-256 hashed in `client_devices`.
- For local automated tests or Swagger exploration, auth can be explicitly bypassed only via `WARDROBEOS_DISABLE_AUTH=true` (defaults to `false`).
- **Future web media note:** Because browser `<img src>` tags cannot send custom `Authorization` headers, `GET /api/v1/media/{image_id}/{variant}` reserves optional short-lived HMAC-signed query authentication (`?exp=<unix>&sig=<hmac>`) in addition to Bearer header auth.

### 1.2 Standard Response & Pagination Envelope
Single resources return the object directly. Paginated collections return:

```json
{
  "items": [ { "..." : "..." } ],
  "page": 1,
  "page_size": 24,
  "total": 148,
  "total_pages": 7,
  "has_next": true
}
```

- Query params: `page` (default `1`, min `1`), `page_size` (default `24`, min `1`, max `100`).
- **Rationale:** Bounded offset pagination is straightforward for both mobile infinite scroll and future desktop/web data tables; cursor pagination can be introduced cleanly if a collection ever grows beyond tens of thousands of items.

### 1.3 Standard Error Envelope
Every non-2xx response returns:

```json
{
  "error": {
    "code": "ITEM_NOT_FOUND",
    "message": "Clothing item was not found.",
    "details": null,
    "request_id": "req_01JXYZ8A2B3C4D5E"
  }
}
```

| HTTP Status | Error Codes |
| --- | --- |
| `400` | `BAD_REQUEST`, `INVALID_FILTER`, `INVALID_IMAGE_FILE` |
| `401` | `UNAUTHORIZED`, `TOKEN_REVOKED`, `INVALID_PAIRING_CODE` |
| `403` | `FORBIDDEN`, `SYSTEM_RESOURCE_PROTECTED` |
| `404` | `ITEM_NOT_FOUND`, `IMAGE_NOT_FOUND`, `CATEGORY_NOT_FOUND`, `NOT_FOUND` |
| `409` | `DUPLICATE_RESOURCE`, `IDEMPOTENCY_CONFLICT`, `CATEGORY_IN_USE` |
| `413` | `FILE_TOO_LARGE` |
| `415` | `UNSUPPORTED_MEDIA_TYPE` |
| `422` | `VALIDATION_ERROR` (includes field-level `details` array) |
| `501` | `FEATURE_DISABLED` (e.g., AI endpoints when no provider is configured) |
| `500` | `INTERNAL_ERROR` |

### 1.4 Idempotency
Write endpoints prone to duplicate submissions over flaky Wi-Fi support an optional (strongly recommended from mobile) header:

```http
Idempotency-Key: <client-generated-uuid>
```

Applied on:
- `POST /api/v1/items`
- `POST /api/v1/items/{item_id}/images`

Replaying the same key with the same payload returns the stored original response without creating duplicates. Replaying the same key with a different payload returns `409 IDEMPOTENCY_CONFLICT`.

---

## 2. Endpoint Summary

| Group | Method | Path | Purpose | Auth |
| --- | --- | --- | --- | --- |
| **Health** | `GET` | `/api/v1/health` | Liveness probe (DB ping) | No |
| **Health** | `GET` | `/api/v1/info` | Server version, capabilities (`ai.enabled`), limits | Yes |
| **Auth** | `POST` | `/api/v1/auth/pair` | Exchange pairing code for device token | No |
| **Auth** | `GET` | `/api/v1/devices` | List paired devices | Yes |
| **Auth** | `DELETE` | `/api/v1/devices/{device_id}` | Revoke a paired device | Yes |
| **Items** | `GET` | `/api/v1/items` | List, search (FTS5), filter, sort, paginate items | Yes |
| **Items** | `POST` | `/api/v1/items` | Create clothing item (with optional relations) | Yes |
| **Items** | `GET` | `/api/v1/items/{item_id}` | Get full item detail | Yes |
| **Items** | `PATCH` | `/api/v1/items/{item_id}` | Partially update item fields/relations | Yes |
| **Items** | `DELETE` | `/api/v1/items/{item_id}` | Soft delete (`?permanent=true` for hard delete + files) | Yes |
| **Items** | `POST` | `/api/v1/items/{item_id}/restore` | Restore a soft-deleted item | Yes |
| **Availability** | `PATCH` | `/api/v1/items/{item_id}/availability` | Update status + append history event | Yes |
| **Availability** | `GET` | `/api/v1/items/{item_id}/availability-history` | Paginated status audit timeline | Yes |
| **Purchase** | `GET` | `/api/v1/items/{item_id}/purchase` | Get item purchase record | Yes |
| **Purchase** | `PUT` | `/api/v1/items/{item_id}/purchase` | Create or replace purchase record | Yes |
| **Purchase** | `DELETE` | `/api/v1/items/{item_id}/purchase` | Remove purchase record | Yes |
| **Attributes** | `PUT` | `/api/v1/items/{item_id}/attributes` | Bulk upsert/replace custom attributes | Yes |
| **Images** | `POST` | `/api/v1/items/{item_id}/images` | Upload photo (`multipart/form-data`) | Yes |
| **Images** | `GET` | `/api/v1/items/{item_id}/images` | List item images metadata | Yes |
| **Images** | `PATCH` | `/api/v1/items/{item_id}/images/{image_id}` | Set primary photo / reorder | Yes |
| **Images** | `DELETE` | `/api/v1/items/{item_id}/images/{image_id}` | Delete image record & disk files | Yes |
| **Media** | `GET` | `/api/v1/media/{image_id}/{variant}` | Serve image bytes (`original` / `medium` / `thumb`) | Yes / Signed |
| **Taxonomy** | `GET` | `/api/v1/categories` | Category tree (`?flat=true` for flat list) | Yes |
| **Taxonomy** | `POST` / `PATCH` / `DELETE` | `/api/v1/categories[/{id}]` | Manage custom categories | Yes |
| **Taxonomy** | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/locations[/{id}]` | Manage storage locations | Yes |
| **Taxonomy** | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/tags[/{id}]` | Manage typed tags | Yes |
| **Taxonomy** | `GET` / `POST` | `/api/v1/colors` | List canonical colors / add custom color | Yes |
| **Meta** | `GET` | `/api/v1/meta/brands` | Distinct brands for autocomplete (`?q=`) | Yes |
| **System** | `GET` | `/api/v1/system/stats` | Wardrobe counts, status breakdown, storage usage | Yes |
| **System** | `POST` | `/api/v1/system/backup` | Trigger safe online SQLite backup | Yes |
| **AI (Future)** | `GET` | `/api/v1/ai/status` | AI enablement & active provider status | Yes |
| **AI (Future)** | `POST` | `/api/v1/items/{item_id}/ai/analyze` | Queue AI analysis job (`501` when disabled) | Yes |
| **AI (Future)** | `GET` | `/api/v1/ai/jobs/{job_id}` | Poll AI job status (`501` when disabled) | Yes |
| **AI (Future)** | `GET` | `/api/v1/items/{item_id}/ai/suggestions` | List pending suggestions | Yes |
| **AI (Future)** | `POST` | `/api/v1/ai/suggestions/{id}/accept` | Apply suggestion to item | Yes |
| **AI (Future)** | `POST` | `/api/v1/ai/suggestions/{id}/reject` | Dismiss suggestion | Yes |

---

## 3. Detailed Endpoint Contracts (Core Flows)

### 3.1 Health & Server Capabilities

#### `GET /api/v1/health` (unauthenticated)
```json
{
  "status": "ok",
  "service": "wardrobeos-backend",
  "server_id": "srv_9a7e...",
  "timestamp": "2026-12-20T16:43:35.000Z"
}
```

#### `GET /api/v1/info`
```json
{
  "version": "0.1.0",
  "server_id": "srv_9a7e...",
  "default_currency": "INR",
  "media": {
    "max_upload_bytes": 26214400,
    "allowed_mime_types": ["image/jpeg", "image/png", "image/webp"],
    "heic_supported": false,
    "variants": ["original", "medium", "thumb"]
  },
  "ai": {
    "enabled": false,
    "provider": null
  }
}
```

---

### 3.2 Device Pairing

#### `POST /api/v1/auth/pair`
Request:
```json
{
  "pairing_code": "742-918",
  "device_name": "Pixel 8",
  "platform": "android"
}
```

Response (`201 Created`):
```json
{
  "device_id": "4e6b1d80-...",
  "device_name": "Pixel 8",
  "access_token": "wos_live_...",
  "server_id": "srv_9a7e...",
  "created_at": "2026-12-20T16:45:00.000Z"
}
```

> Pairing codes are generated by the laptop backend CLI/startup helper, expire after 5 minutes, are single-use, and are rate-limited to mitigate brute forcing on shared Wi-Fi.

---

### 3.3 Clothing Items

#### `GET /api/v1/items` — Search, Filter & Sort
Query parameters:

| Parameter | Type | Description |
| --- | --- | --- |
| `q` | `string` | Full-text search via SQLite FTS5 (name, description, brand, size, pattern, notes). |
| `category_id` | `uuid` | Filter by category. |
| `include_subcategories` | `bool` | Default `true`; includes child categories recursively. |
| `location_id` | `uuid` | Filter by storage location. |
| `color_id` | `uuid` (repeatable) | Filter items matching any (or all with `color_match=all`) supplied colors. |
| `tag_id` | `uuid` (repeatable) | Filter items matching tags (`tag_match=any\|all`, default `all`). |
| `brand` | `string` | Case-insensitive brand filter. |
| `availability_status` | `enum` (repeatable) | e.g., `available`, `laundry`. |
| `condition` | `enum` (repeatable) | e.g., `like_new`, `good`. |
| `is_favorite` | `bool` | Filter starred items. |
| `include_archived` | `bool` | Default `false`. |
| `only_deleted` | `bool` | Default `false` (trash view). |
| `min_price_cents` / `max_price_cents` | `int` | Purchase price range filter. |
| `purchased_after` / `purchased_before` | `date` | `YYYY-MM-DD` purchase date range. |
| `sort` | `enum` | `newest` (default), `oldest`, `updated_desc`, `name_asc`, `name_desc`, `price_asc`, `price_desc`, `purchased_desc`. |
| `page` / `page_size` | `int` | Pagination (`page_size` max `100`). |

Item summary object inside `items[]`:
```json
{
  "id": "b1f2c3d4-...",
  "name": "Navy Linen Button-Down",
  "category": { "id": "...", "name": "Shirts", "slug": "shirts" },
  "brand": "Uniqlo",
  "size_label": "M",
  "condition": "like_new",
  "availability_status": "available",
  "is_favorite": true,
  "is_archived": false,
  "primary_image": {
    "id": "9876...",
    "processing_status": "ready",
    "thumb_url": "/api/v1/media/9876.../thumb",
    "medium_url": "/api/v1/media/9876.../medium",
    "width": 3024,
    "height": 4032
  },
  "colors": [
    { "id": "...", "name": "Navy", "hex_code": "#1F305E", "is_primary": true }
  ],
  "tags": [
    { "id": "...", "name": "Summer", "tag_type": "season" }
  ],
  "price_cents": 249900,
  "currency": "INR",
  "created_at": "2026-12-20T16:40:00.000Z",
  "updated_at": "2026-12-20T16:40:00.000Z"
}
```

#### `POST /api/v1/items`
Creates an item and optionally attaches colors, tags, attributes, and an initial purchase record in a **single database transaction**. Also inserts an initial `availability_events` row (`from_status: null`, `to_status: <status>`).

Request:
```json
{
  "name": "Navy Linen Button-Down",
  "description": "Breathable relaxed shirt for warm weather.",
  "category_id": "cat-shirts-uuid",
  "location_id": "loc-closet-uuid",
  "brand": "Uniqlo",
  "size_label": "M",
  "fit": "relaxed",
  "pattern": "solid",
  "condition": "like_new",
  "availability_status": "available",
  "care_instructions": "Cold gentle wash, hang dry.",
  "is_favorite": false,
  "color_ids": ["color-navy-uuid"],
  "primary_color_id": "color-navy-uuid",
  "tag_ids": ["tag-summer-uuid", "tag-linen-uuid"],
  "attributes": [
    { "attr_key": "sleeve_length", "attr_value": "long", "value_type": "text" },
    { "attr_key": "fabric_gsm", "attr_value": "165", "value_type": "number", "unit": "gsm" }
  ],
  "purchase": {
    "purchased_at": "2026-11-12",
    "store_name": "Uniqlo Select Citywalk",
    "price_cents": 249900,
    "currency": "INR",
    "payment_method": "UPI"
  }
}
```

Response (`201 Created`): Full item detail payload (includes `images: []`, `attributes`, `purchase`, `location`, `description`, `care_instructions`, `status_note`, `deleted_at`).

#### `PATCH /api/v1/items/{item_id}`
Partial update (only supplied fields change). If `availability_status` changes via `PATCH`, the backend still records an `availability_events` row automatically; however, dedicated `PATCH /api/v1/items/{item_id}/availability` is preferred when capturing `reason`, `notes`, or `location_id`.

#### `DELETE /api/v1/items/{item_id}`
- Default: soft delete (`deleted_at` set, `200 OK` with `{ id, deleted_at }` or `204`).
- `?permanent=true`: hard deletes DB row (cascading child rows) and removes all original + derived image files from disk.

---

### 3.4 Availability Updates

#### `PATCH /api/v1/items/{item_id}/availability`
Request:
```json
{
  "availability_status": "laundry",
  "location_id": "loc-laundry-basket-uuid",
  "reason": "Post-wear wash",
  "notes": "Delicate cycle"
}
```

Response (`200 OK`): Returns updated status fields plus the created `event` object.

---

### 3.5 Image Upload & Media Serving

#### `POST /api/v1/items/{item_id}/images`
- Content-Type: `multipart/form-data`
- Form fields:
  - `file` (required): image binary
  - `is_primary` (optional bool, defaults to `true` if item currently has no images)
  - `capture_source` (optional enum: `camera` | `gallery` | `desktop_upload` | `api`)
  - `captured_at` (optional ISO-8601 string)

Response (`201 Created`):
```json
{
  "id": "9876...",
  "item_id": "b1f2c3d4-...",
  "mime_type": "image/jpeg",
  "file_size_bytes": 2483910,
  "width": 3024,
  "height": 4032,
  "sha256": "e3b0c442...",
  "is_primary": true,
  "sort_order": 0,
  "capture_source": "camera",
  "processing_status": "ready",
  "duplicate_warning": false,
  "thumb_url": "/api/v1/media/9876.../thumb",
  "medium_url": "/api/v1/media/9876.../medium",
  "original_url": "/api/v1/media/9876.../original",
  "created_at": "2026-12-20T16:46:12.000Z"
}
```

> If thumbnail/medium generation is queued asynchronously (e.g., very large images), `processing_status` is `"pending"` and clients can display a placeholder and re-fetch shortly after.

#### `GET /api/v1/media/{image_id}/{variant}`
- `variant` ∈ `{ thumb, medium, original }`
- Headers returned:
  - `Content-Type` (`image/webp` for `thumb`/`medium`, verified original MIME for `original`)
  - `ETag: "<sha256>-<variant>"`
  - `Cache-Control: private, max-age=31536000, immutable`
  - Honors `If-None-Match` → `304 Not Modified`.

---

### 3.6 System Stats & Backup

#### `GET /api/v1/system/stats`
```json
{
  "total_active_items": 148,
  "archived_items": 12,
  "deleted_items": 3,
  "total_images": 312,
  "media_disk_bytes": 542109821,
  "by_availability": {
    "available": 129,
    "laundry": 11,
    "dry_cleaning": 2,
    "lent_out": 1,
    "stored": 5
  },
  "by_category": [
    { "category_id": "...", "name": "Tops", "count": 64 }
  ],
  "total_purchase_value": {
    "by_currency": { "INR": 18450000 }
  }
}
```

#### `POST /api/v1/system/backup`
Creates a consistent SQLite online backup in `<WARDROBEOS_DATA_DIR>/backups/` and returns `{ backup_filename, size_bytes, created_at }`.
