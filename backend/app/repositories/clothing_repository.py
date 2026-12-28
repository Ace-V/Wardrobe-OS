"""Repository for ClothingItem CRUD, search, filtering, sorting, and pagination."""

from __future__ import annotations

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import AvailabilityStatus, ClothingItem, Occasion, Season

_SORT_COLUMNS = {
    "created_at": ClothingItem.created_at,
    "updated_at": ClothingItem.updated_at,
    "name": ClothingItem.name,
    "purchase_price": ClothingItem.purchase_price,
    "purchase_date": ClothingItem.purchase_date,
}


def _eager_options() -> tuple:
    return (
        joinedload(ClothingItem.category),
        joinedload(ClothingItem.subcategory),
        joinedload(ClothingItem.brand),
        selectinload(ClothingItem.images),
        selectinload(ClothingItem.seasons),
        selectinload(ClothingItem.occasions),
    )


class ClothingRepository:
    """Data access layer for clothing items."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, item_id: str) -> ClothingItem | None:
        stmt = select(ClothingItem).where(ClothingItem.id == item_id).options(*_eager_options())
        return self._db.scalar(stmt)

    def create(self, item: ClothingItem) -> ClothingItem:
        self._db.add(item)
        self._db.commit()
        created = self.get_by_id(item.id)
        assert created is not None
        return created

    def update(self, item: ClothingItem) -> ClothingItem:
        self._db.add(item)
        self._db.commit()
        updated = self.get_by_id(item.id)
        assert updated is not None
        return updated

    def delete(self, item: ClothingItem) -> None:
        self._db.delete(item)
        self._db.commit()

    def list_all_available(self) -> list[ClothingItem]:
        """Return all AVAILABLE clothing items without pagination truncation."""
        stmt = (
            select(ClothingItem)
            .where(ClothingItem.availability_status == AvailabilityStatus.AVAILABLE)
            .options(*_eager_options())
            .order_by(asc(ClothingItem.name), desc(ClothingItem.id))
        )
        return list(self._db.scalars(stmt).unique().all())

    def list_items(
        self,
        *,
        q: str | None = None,
        category_id: str | None = None,
        subcategory_id: str | None = None,
        brand_id: str | None = None,
        color: str | None = None,
        season_id: str | None = None,
        occasion_id: str | None = None,
        availability_status: AvailabilityStatus | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ClothingItem], int]:
        """Return filtered, sorted, paginated clothing items and total match count."""
        conditions = []

        if q and q.strip():
            pattern = f"%{q.strip()}%"
            conditions.append(ClothingItem.name.ilike(pattern))
        if category_id:
            conditions.append(ClothingItem.category_id == category_id)
        if subcategory_id:
            conditions.append(ClothingItem.subcategory_id == subcategory_id)
        if brand_id:
            conditions.append(ClothingItem.brand_id == brand_id)
        if color and color.strip():
            color_term = color.strip().lower()
            conditions.append(
                or_(
                    func.lower(ClothingItem.primary_color) == color_term,
                    func.lower(ClothingItem.secondary_color) == color_term,
                )
            )
        if availability_status is not None:
            conditions.append(ClothingItem.availability_status == availability_status)
        if season_id:
            conditions.append(ClothingItem.seasons.any(Season.id == season_id))
        if occasion_id:
            conditions.append(ClothingItem.occasions.any(Occasion.id == occasion_id))

        count_stmt = select(func.count(ClothingItem.id))
        data_stmt = select(ClothingItem).options(*_eager_options())

        if conditions:
            count_stmt = count_stmt.where(*conditions)
            data_stmt = data_stmt.where(*conditions)

        total = int(self._db.scalar(count_stmt) or 0)

        sort_col = _SORT_COLUMNS.get(sort_by, ClothingItem.created_at)
        order_fn = asc if sort_order == "asc" else desc
        data_stmt = data_stmt.order_by(order_fn(sort_col), desc(ClothingItem.id))

        offset = (page - 1) * page_size
        data_stmt = data_stmt.offset(offset).limit(page_size)

        items = list(self._db.scalars(data_stmt).unique().all())
        return items, total
