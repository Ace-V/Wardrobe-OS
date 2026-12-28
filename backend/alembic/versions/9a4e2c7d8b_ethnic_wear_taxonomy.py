"""Promote Ethnic Wear to a root category with Indian ethnic subcategories.

Revision ID: 9a4e2c7d8b
Revises: 7c0a5f2a1b

Notes on data safety:
- Additive and idempotent: safe to run multiple times without duplicating rows.
- Never deletes the legacy ``Other > Ethnic Wear`` subcategory row.
- If existing clothing items reference ``Other > Ethnic Wear``, they are safely
  reassigned to the new root ``Ethnic Wear`` category with ``subcategory_id = NULL``
  so the user can refine them into Kurtas, Nehru Jackets, etc. without data loss.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op

revision: str = "9a4e2c7d8b"
down_revision: str | None = "7c0a5f2a1b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ETHNIC_WEAR_SUBCATEGORIES: tuple[tuple[str, str], ...] = (
    ("Kurtas", "kurtas"),
    ("Nehru Jackets", "nehru-jackets"),
    ("Waistcoats", "waistcoats"),
    ("Sherwanis", "sherwanis"),
    ("Bandhgalas", "bandhgalas"),
    ("Ethnic Jackets", "ethnic-jackets"),
    ("Traditional Vests", "traditional-vests"),
    ("Ethnic Sets", "ethnic-sets"),
)


def upgrade() -> None:
    conn = op.get_bind()
    now = datetime.now(tz=UTC).replace(tzinfo=None)

    # Bump 'Other' sort_order to keep it last if it still occupies slot 5.
    conn.execute(
        sa.text(
            "UPDATE categories SET sort_order = 6, updated_at = :now "
            "WHERE slug = 'other' AND parent_id IS NULL AND sort_order = 5"
        ),
        {"now": now},
    )

    # Ensure root 'Ethnic Wear' category exists.
    existing = conn.execute(
        sa.text("SELECT id FROM categories WHERE slug = 'ethnic-wear' LIMIT 1")
    ).fetchone()
    if existing is None:
        ethnic_id = str(uuid.uuid4())
        conn.execute(
            sa.text(
                "INSERT INTO categories "
                "(id, name, slug, description, parent_id, sort_order, is_system, "
                "created_at, updated_at) "
                "VALUES (:id, :name, :slug, :desc, NULL, 5, 1, :now, :now)"
            ),
            {
                "id": ethnic_id,
                "name": "Ethnic Wear",
                "slug": "ethnic-wear",
                "desc": "Traditional and festive ethnic clothing.",
                "now": now,
            },
        )
    else:
        ethnic_id = str(existing[0])

    # Insert all Ethnic Wear subcategories idempotently.
    for sort_order, (name, slug) in enumerate(ETHNIC_WEAR_SUBCATEGORIES):
        sub_exists = conn.execute(
            sa.text(
                "SELECT id FROM subcategories "
                "WHERE category_id = :cat_id AND slug = :slug LIMIT 1"
            ),
            {"cat_id": ethnic_id, "slug": slug},
        ).fetchone()
        if sub_exists is None:
            conn.execute(
                sa.text(
                    "INSERT INTO subcategories "
                    "(id, category_id, name, slug, description, sort_order, is_system, "
                    "created_at, updated_at) "
                    "VALUES (:id, :cat_id, :name, :slug, NULL, :sort_order, 1, :now, :now)"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "cat_id": ethnic_id,
                    "name": name,
                    "slug": slug,
                    "sort_order": sort_order,
                    "now": now,
                },
            )

    # Safely migrate items pointing to legacy 'Other > Ethnic Wear' subcategory.
    # The legacy subcategory row itself is intentionally preserved.
    other_cat = conn.execute(
        sa.text("SELECT id FROM categories WHERE slug = 'other' AND parent_id IS NULL LIMIT 1")
    ).fetchone()
    if other_cat is not None:
        legacy_sub = conn.execute(
            sa.text(
                "SELECT id FROM subcategories "
                "WHERE category_id = :other_id AND slug = 'ethnic-wear' LIMIT 1"
            ),
            {"other_id": str(other_cat[0])},
        ).fetchone()
        if legacy_sub is not None:
            conn.execute(
                sa.text(
                    "UPDATE clothing_items "
                    "SET category_id = :ethnic_id, subcategory_id = NULL, updated_at = :now "
                    "WHERE subcategory_id = :legacy_sub_id"
                ),
                {
                    "ethnic_id": ethnic_id,
                    "legacy_sub_id": str(legacy_sub[0]),
                    "now": now,
                },
            )


def downgrade() -> None:
    conn = op.get_bind()
    now = datetime.now(tz=UTC).replace(tzinfo=None)

    ethnic_cat = conn.execute(
        sa.text("SELECT id FROM categories WHERE slug = 'ethnic-wear' LIMIT 1")
    ).fetchone()
    if ethnic_cat is None:
        return
    ethnic_id = str(ethnic_cat[0])

    other_cat = conn.execute(
        sa.text("SELECT id FROM categories WHERE slug = 'other' AND parent_id IS NULL LIMIT 1")
    ).fetchone()
    if other_cat is not None:
        other_id = str(other_cat[0])
        legacy_sub = conn.execute(
            sa.text(
                "SELECT id FROM subcategories "
                "WHERE category_id = :other_id AND slug = 'ethnic-wear' LIMIT 1"
            ),
            {"other_id": other_id},
        ).fetchone()
        if legacy_sub is not None:
            conn.execute(
                sa.text(
                    "UPDATE clothing_items "
                    "SET category_id = :other_id, subcategory_id = :legacy_sub_id, "
                    "updated_at = :now "
                    "WHERE category_id = :ethnic_id"
                ),
                {
                    "other_id": other_id,
                    "legacy_sub_id": str(legacy_sub[0]),
                    "ethnic_id": ethnic_id,
                    "now": now,
                },
            )

    # Delete newly added subcategories only if unreferenced.
    for _, slug in ETHNIC_WEAR_SUBCATEGORIES:
        sub = conn.execute(
            sa.text(
                "SELECT id FROM subcategories WHERE category_id = :cat_id AND slug = :slug LIMIT 1"
            ),
            {"cat_id": ethnic_id, "slug": slug},
        ).fetchone()
        if sub is None:
            continue
        ref_count = conn.execute(
            sa.text("SELECT count(*) FROM clothing_items WHERE subcategory_id = :sub_id"),
            {"sub_id": str(sub[0])},
        ).scalar()
        if (ref_count or 0) == 0:
            conn.execute(
                sa.text("DELETE FROM subcategories WHERE id = :sub_id"),
                {"sub_id": str(sub[0])},
            )

    cat_refs = conn.execute(
        sa.text("SELECT count(*) FROM clothing_items WHERE category_id = :cat_id"),
        {"cat_id": ethnic_id},
    ).scalar()
    sub_refs = conn.execute(
        sa.text("SELECT count(*) FROM subcategories WHERE category_id = :cat_id"),
        {"cat_id": ethnic_id},
    ).scalar()
    if (cat_refs or 0) == 0 and (sub_refs or 0) == 0:
        conn.execute(sa.text("DELETE FROM categories WHERE id = :cat_id"), {"cat_id": ethnic_id})

    conn.execute(
        sa.text(
            "UPDATE categories SET sort_order = 5, updated_at = :now "
            "WHERE slug = 'other' AND parent_id IS NULL AND sort_order = 6"
        ),
        {"now": now},
    )
