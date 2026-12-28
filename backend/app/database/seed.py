"""Idempotent seed script for initial categories, subcategories, seasons, and occasions."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import create_db_engine, create_session_factory
from app.models.taxonomy import Category, Occasion, Season, Subcategory

logger = logging.getLogger(__name__)


def _slugify(value: str) -> str:
    slug = value.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    return slug.strip("-")


INITIAL_CATEGORIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Tops", ("T-Shirts", "Shirts", "Polos", "Sweatshirts", "Hoodies", "Sweaters")),
    ("Bottoms", ("Jeans", "Trousers", "Chinos", "Shorts", "Joggers")),
    ("Outerwear", ("Jackets", "Blazers", "Coats", "Overshirts")),
    ("Footwear", ("Sneakers", "Formal Shoes", "Boots", "Sandals", "Slippers")),
    ("Accessories", ("Watches", "Belts", "Sunglasses", "Caps", "Bags")),
    (
        "Ethnic Wear",
        (
            "Kurtas",
            "Nehru Jackets",
            "Waistcoats",
            "Sherwanis",
            "Bandhgalas",
            "Ethnic Jackets",
            "Traditional Vests",
            "Ethnic Sets",
        ),
    ),
    ("Other", ("Sportswear", "Other")),
)

INITIAL_SEASONS: tuple[str, ...] = (
    "Spring",
    "Summer",
    "Autumn",
    "Winter",
    "All-Season",
)

INITIAL_OCCASIONS: tuple[str, ...] = (
    "Casual",
    "Formal",
    "Business",
    "Party",
    "Sports",
    "Travel",
    "Loungewear",
    "Festive",
)


@dataclass(frozen=True)
class SeedSummary:
    """Counts of newly inserted seed records."""

    categories_created: int
    subcategories_created: int
    seasons_created: int
    occasions_created: int


def seed_database(session: Session) -> SeedSummary:
    """Populate initial taxonomy records idempotently within a transaction."""
    categories_created = 0
    subcategories_created = 0
    seasons_created = 0
    occasions_created = 0

    for cat_order, (cat_name, sub_names) in enumerate(INITIAL_CATEGORIES):
        cat_slug = _slugify(cat_name)
        category = session.scalar(select(Category).where(Category.slug == cat_slug))
        if category is None:
            category = Category(
                name=cat_name,
                slug=cat_slug,
                sort_order=cat_order,
                is_system=True,
            )
            session.add(category)
            session.flush()
            categories_created += 1

        for sub_order, sub_name in enumerate(sub_names):
            sub_slug = _slugify(sub_name)
            existing_sub = session.scalar(
                select(Subcategory).where(
                    Subcategory.category_id == category.id,
                    Subcategory.slug == sub_slug,
                )
            )
            if existing_sub is None:
                session.add(
                    Subcategory(
                        category_id=category.id,
                        name=sub_name,
                        slug=sub_slug,
                        sort_order=sub_order,
                        is_system=True,
                    )
                )
                subcategories_created += 1

    for season_order, season_name in enumerate(INITIAL_SEASONS):
        season_slug = _slugify(season_name)
        if session.scalar(select(Season).where(Season.slug == season_slug)) is None:
            session.add(
                Season(
                    name=season_name,
                    slug=season_slug,
                    sort_order=season_order,
                    is_system=True,
                )
            )
            seasons_created += 1

    for occasion_order, occasion_name in enumerate(INITIAL_OCCASIONS):
        occasion_slug = _slugify(occasion_name)
        if session.scalar(select(Occasion).where(Occasion.slug == occasion_slug)) is None:
            session.add(
                Occasion(
                    name=occasion_name,
                    slug=occasion_slug,
                    sort_order=occasion_order,
                    is_system=True,
                )
            )
            occasions_created += 1

    session.commit()
    return SeedSummary(
        categories_created=categories_created,
        subcategories_created=subcategories_created,
        seasons_created=seasons_created,
        occasions_created=occasions_created,
    )


def main() -> None:
    """CLI entrypoint: ``poetry run python -m app.database.seed``."""
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as session:
            summary = seed_database(session)
        logger.info(
            "Seed complete: %s categories, %s subcategories, %s seasons, %s occasions created.",
            summary.categories_created,
            summary.subcategories_created,
            summary.seasons_created,
            summary.occasions_created,
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
