"""add account ownership and quota index to AI jobs"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "1d3f5a7c9e"
down_revision: str | None = "8c1d2e4f6a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("ai_jobs", sa.Column("owner_key", sa.String(length=128), nullable=True))
    op.create_index("ix_ai_jobs_owner_created", "ai_jobs", ["owner_key", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_ai_jobs_owner_created", table_name="ai_jobs")
    op.drop_column("ai_jobs", "owner_key")
