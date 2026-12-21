# WardrobeOS — Database Design (Milestone 2 Implemented)

> **Status:** Implemented (Milestone 2)  
> **Engine:** SQLite 3 (WAL mode + foreign keys enforced) via SQLAlchemy 2.0 & Alembic  
> **Migration Revision:** `51d64442abef_initial_schema.py`  
> **Last Updated:** 2026-12-20

---

## 1. Design Principles & SQLite Configuration

- **Single local source of truth:** One SQLite database file (default `<repo-root>/data/wardrobe.db`, configurable via `WARDROBEOS_DATA_DIR` / `WARDROBEOS_DATABASE_URL`).
- **No binary photos in SQLite:** `clothing_images.file_path` stores only a relative path under `WARDROBEOS_MEDIA_DIR` (e.g., `originals/2026/12/<id>.jpg`).
- **UUID primary keys (`TEXT(36)`):** Lowercase UUIDv4 strings across all entities.
- **UTC timestamps:** Stored via SQLAlchemy `DateTime(timezone=True)`.
- **Future AI readiness (no AI implemented):** Nullable JSON `ai_metadata` columns on `clothing_items` and `clothing_images` accommodate optional future AI-generated metadata without requiring structural migrations.
- **Strict referential integrity:** Applied on every SQLite connection in `app/database/session.py`:
  - `PRAGMA foreign_keys = ON`
  - `PRAGMA journal_mode = WAL`
  - `PRAGMA synchronous = NORMAL`
  - `PRAGMA busy_timeout = 5000`
  - `PRAGMA temp_store = MEMORY`

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    CATEGORIES ||--o{ CATEGORIES : "parent_id (hierarchical)"
    CATEGORIES ||--o{ SUBCATEGORIES : "has"
    CATEGORIES ||--o{ CLOTHING_ITEMS : "categorizes"
    SUBCATEGORIES ||--o{ CLOTHING_ITEMS : "subcategorizes"
    BRANDS ||--o{ CLOTHING_ITEMS : "made by"

    CLOTHING_ITEMS ||--o{ CLOTHING_IMAGES : "has photos (cascade delete)"
    CLOTHING_ITEMS ||--o{ CLOTHING_ITEM_SEASONS : "tagged"
    SEASONS ||--o{ CLOTHING_ITEM_SEASONS : "classifies"
    CLOTHING_ITEMS ||--o{ CLOTHING_ITEM_OCCASIONS : "tagged"
    OCCASIONS ||--o{ CLOTHING_ITEM_OCCASIONS : "classifies"

    CATEGORIES {
        text id PK
        text name
        text slug UK
        text description
        text parent_id FK
        integer sort_order
        boolean is_system
        datetime created_at
        datetime updated_at
    }

    SUBCATEGORIES {
        text id PK
        text category_id FK
        text name
        text slug
        text description
        integer sort_order
        boolean is_system
        datetime created_at
        datetime updated_at
    }

    BRANDS {
        text id PK
        text name UK
        text slug UK
        text website
        text notes
        datetime created_at
        datetime updated_at
    }

    SEASONS {
        text id PK
        text name UK
        text slug UK
        integer sort_order
        boolean is_system
        datetime created_at
        datetime updated_at
    }

    OCCASIONS {
        text id PK
        text name UK
        text slug UK
        integer sort_order
        boolean is_system
        datetime created_at
        datetime updated_at
    }

    CLOTHING_ITEMS {
        text id PK
        text name
        text description
        text category_id FK
        text subcategory_id FK
        text brand_id FK
        text primary_color
        text secondary_color
        text pattern
        text fabric
        text fit
        text gender
        date purchase_date
        numeric purchase_price
        text currency
        text availability_status
        json ai_metadata
        datetime created_at
        datetime updated_at
    }

    CLOTHING_IMAGES {
        text id PK
        text clothing_item_id FK
        text file_path UK
        text original_filename
        text image_format
        integer file_size_bytes
        integer width
        integer height
        text image_type
        boolean is_primary
        datetime uploaded_at
        json ai_metadata
    }

    CLOTHING_ITEM_SEASONS {
        text clothing_item_id PK,FK
        text season_id PK,FK
    }

    CLOTHING_ITEM_OCCASIONS {
        text clothing_item_id PK,FK
        text occasion_id PK,FK
    }
```

---

## 3. Enumerations

| Enum | Values |
| --- | --- |
| `AvailabilityStatus` | `AVAILABLE`, `IN_LAUNDRY`, `STORED_AWAY`, `DONATED`, `DISCARDED` |
| `ImageType` | `FRONT`, `BACK`, `DETAIL`, `OTHER` |

---

## 4. Key Constraints & Delete Semantics

- `clothing_items.purchase_price`: `CHECK (purchase_price IS NULL OR purchase_price >= 0)`
- `clothing_items.currency`: `CHECK (length(currency) = 3)` (default `"INR"`)
- `clothing_images.file_size_bytes`: `CHECK (file_size_bytes > 0)`
- `clothing_images.width` / `height`: `CHECK (IS NULL OR > 0)`
- `clothing_images.file_path`: `UNIQUE`
- `uq_clothing_images_primary_per_item`: Partial unique index ensuring at most one primary photo (`is_primary = 1`) per clothing item.
- `categories`: Partial unique indexes enforcing unique names at root level (`parent_id IS NULL`) and among siblings (`parent_id IS NOT NULL`).
- **On deleting a `ClothingItem`:**
  - `clothing_images` rows are **deleted** (`ON DELETE CASCADE`).
  - `clothing_item_seasons` and `clothing_item_occasions` join rows are **deleted** (`ON DELETE CASCADE`).
  - Referenced `categories`, `subcategories`, `brands`, `seasons`, and `occasions` remain intact.
- **On deleting taxonomy rows:**
  - `categories` referenced by items or subcategories are protected (`ON DELETE RESTRICT`).
  - `subcategories` and `brands` referenced by items nullify the item's FK (`ON DELETE SET NULL`).

---

## 5. Migrations, Seeding & Storage Integrity

### Alembic Commands (from `backend/`)
```powershell
poetry run alembic upgrade head
poetry run alembic downgrade base
poetry run alembic revision --autogenerate -m "describe_change"
```
Alembic is configured in [alembic/env.py](./backend/alembic/env.py) with `render_as_batch=True` for SQLite compatibility and `PRAGMA foreign_keys = ON` registered via a SQLAlchemy `connect` event listener (avoiding implicit pre-migration transactions). It reads the DB URL dynamically from `app.core.config.get_settings()`.

### Storage Integrity Check
```powershell
poetry run python -m app.services.storage_integrity
```
Compares all `clothing_images` rows against `data/clothing_images/` (per-item `original/` and `thumbnails/`) and `data/tmp/`, emitting a JSON report of missing originals, missing thumbnails, orphaned files, stale temp files, and invalid paths.

### Idempotent Seed Script (`app/database/seed.py`)
```powershell
poetry run python -m app.database.seed
```
Populates:
- **6 Categories & 28 Subcategories:**
  - **Tops:** T-Shirts, Shirts, Polos, Sweatshirts, Hoodies, Sweaters
  - **Bottoms:** Jeans, Trousers, Chinos, Shorts, Joggers
  - **Outerwear:** Jackets, Blazers, Coats, Overshirts
  - **Footwear:** Sneakers, Formal Shoes, Boots, Sandals, Slippers
  - **Accessories:** Watches, Belts, Sunglasses, Caps, Bags
  - **Other:** Ethnic Wear, Sportswear, Other
- **5 Seasons:** Spring, Summer, Autumn, Winter, All-Season
- **8 Occasions:** Casual, Formal, Business, Party, Sports, Travel, Loungewear, Festive
