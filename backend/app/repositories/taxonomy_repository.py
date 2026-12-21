"""Repository for categories, subcategories, brands, seasons, and occasions."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Brand, Category, Occasion, Season, Subcategory


class TaxonomyRepository:
    """Data access operations for taxonomy entities."""

    def __init__(self, db: Session) -> None:
        self._db = db

    # --- Categories & Subcategories ---

    def list_categories(self) -> list[Category]:
        """Return all categories ordered by ``sort_order`` with subcategories loaded."""
        stmt = (
            select(Category)
            .options(selectinload(Category.subcategories))
            .order_by(Category.sort_order, Category.name)
        )
        return list(self._db.scalars(stmt).all())

    def get_category(self, category_id: str) -> Category | None:
        stmt = (
            select(Category)
            .where(Category.id == category_id)
            .options(selectinload(Category.subcategories))
        )
        return self._db.scalar(stmt)

    def get_subcategory(self, subcategory_id: str) -> Subcategory | None:
        return self._db.get(Subcategory, subcategory_id)

    # --- Brands ---

    def list_brands(self, query: str | None = None) -> list[Brand]:
        stmt = select(Brand).order_by(func.lower(Brand.name))
        if query:
            stmt = stmt.where(Brand.name.ilike(f"%{query.strip()}%"))
        return list(self._db.scalars(stmt).all())

    def get_brand(self, brand_id: str) -> Brand | None:
        return self._db.get(Brand, brand_id)

    def find_brand_by_name_or_slug(
        self, name: str, slug: str, *, exclude_id: str | None = None
    ) -> Brand | None:
        stmt = select(Brand).where((func.lower(Brand.name) == name.lower()) | (Brand.slug == slug))
        if exclude_id is not None:
            stmt = stmt.where(Brand.id != exclude_id)
        return self._db.scalar(stmt)

    def create_brand(self, brand: Brand) -> Brand:
        self._db.add(brand)
        self._db.commit()
        self._db.refresh(brand)
        return brand

    def update_brand(self, brand: Brand) -> Brand:
        self._db.add(brand)
        self._db.commit()
        self._db.refresh(brand)
        return brand

    def delete_brand(self, brand: Brand) -> None:
        self._db.delete(brand)
        self._db.commit()

    # --- Seasons & Occasions ---

    def list_seasons(self) -> list[Season]:
        stmt = select(Season).order_by(Season.sort_order, Season.name)
        return list(self._db.scalars(stmt).all())

    def list_occasions(self) -> list[Occasion]:
        stmt = select(Occasion).order_by(Occasion.sort_order, Occasion.name)
        return list(self._db.scalars(stmt).all())

    def list_seasons_by_ids(self, season_ids: list[str]) -> list[Season]:
        if not season_ids:
            return []
        stmt = select(Season).where(Season.id.in_(season_ids))
        return list(self._db.scalars(stmt).all())

    def list_occasions_by_ids(self, occasion_ids: list[str]) -> list[Occasion]:
        if not occasion_ids:
            return []
        stmt = select(Occasion).where(Occasion.id.in_(occasion_ids))
        return list(self._db.scalars(stmt).all())
