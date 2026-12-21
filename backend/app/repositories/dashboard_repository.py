"""Repository for dashboard aggregate queries."""

from __future__ import annotations

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import AvailabilityStatus, Category, ClothingItem


def _summary_options() -> tuple:
    return (
        joinedload(ClothingItem.category),
        joinedload(ClothingItem.subcategory),
        joinedload(ClothingItem.brand),
        selectinload(ClothingItem.images),
        selectinload(ClothingItem.seasons),
        selectinload(ClothingItem.occasions),
    )


class DashboardRepository:
    """Efficient read-only aggregate queries for dashboard summary."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def count_items(self) -> int:
        return int(self._db.scalar(select(func.count(ClothingItem.id))) or 0)

    def count_categories(self) -> int:
        return int(self._db.scalar(select(func.count(Category.id))) or 0)

    def category_item_counts(self) -> list[tuple[str, str, str, int]]:
        """Return ``(category_id, name, slug, item_count)`` for all categories."""
        stmt = (
            select(
                Category.id,
                Category.name,
                Category.slug,
                func.count(ClothingItem.id).label("item_count"),
            )
            .outerjoin(ClothingItem, ClothingItem.category_id == Category.id)
            .group_by(Category.id, Category.name, Category.slug, Category.sort_order)
            .order_by(Category.sort_order, Category.name)
        )
        return [(row[0], row[1], row[2], int(row[3])) for row in self._db.execute(stmt).all()]

    def availability_distribution(self) -> dict[str, int]:
        """Return count per ``AvailabilityStatus`` including zero counts."""
        distribution = {status.value: 0 for status in AvailabilityStatus}
        stmt = select(ClothingItem.availability_status, func.count(ClothingItem.id)).group_by(
            ClothingItem.availability_status
        )
        for status_val, count in self._db.execute(stmt).all():
            key = (
                status_val.value if isinstance(status_val, AvailabilityStatus) else str(status_val)
            )
            distribution[key] = int(count)
        return distribution

    def recently_added(self, limit: int = 5) -> list[ClothingItem]:
        stmt = (
            select(ClothingItem)
            .options(*_summary_options())
            .order_by(desc(ClothingItem.created_at), desc(ClothingItem.id))
            .limit(limit)
        )
        return list(self._db.scalars(stmt).unique().all())

    def recently_updated(self, limit: int = 5) -> list[ClothingItem]:
        stmt = (
            select(ClothingItem)
            .options(*_summary_options())
            .order_by(desc(ClothingItem.updated_at), desc(ClothingItem.id))
            .limit(limit)
        )
        return list(self._db.scalars(stmt).unique().all())
