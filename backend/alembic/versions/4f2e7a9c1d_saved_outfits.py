"""add saved outfits and feedback for Phase 1"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "4f2e7a9c1d"
down_revision: str | None = "9a4e2c7d8b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "saved_outfits",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_key", sa.String(length=128), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("item_ids", sa.JSON(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("occasion_fit", sa.String(length=200), nullable=True),
        sa.Column("weather_fit", sa.String(length=200), nullable=True),
        sa.Column("occasion", sa.String(length=100), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_saved_outfits")),
    )
    op.create_index("ix_saved_outfits_owner_created", "saved_outfits", ["owner_key", "created_at"])
    op.create_table(
        "outfit_feedback",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("outfit_id", sa.String(length=36), nullable=False),
        sa.Column("owner_key", sa.String(length=128), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("signals", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_outfit_feedback")),
        sa.UniqueConstraint("outfit_id", "owner_key", name="uq_outfit_feedback_outfit_owner"),
    )
    op.create_index(
        "ix_outfit_feedback_owner_created", "outfit_feedback", ["owner_key", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_outfit_feedback_owner_created", table_name="outfit_feedback")
    op.drop_table("outfit_feedback")
    op.drop_index("ix_saved_outfits_owner_created", table_name="saved_outfits")
    op.drop_table("saved_outfits")
