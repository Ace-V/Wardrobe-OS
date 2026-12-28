"""Tests for SQLAlchemy 2.0 models, relationships, constraints, Alembic, and seeding."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from alembic.config import Config
from app.core.config import BACKEND_DIR, Settings
from app.database.seed import seed_database
from app.database.session import create_db_engine, create_session_factory
from app.models import (
    AvailabilityStatus,
    Brand,
    Category,
    ClothingImage,
    ClothingItem,
    ImageType,
    Occasion,
    Season,
    Subcategory,
    clothing_item_occasions,
    clothing_item_seasons,
)


@pytest.fixture()
def db_session(tmp_path: Path) -> Session:
    """Create a migrated SQLite database via Alembic and yield a session."""
    db_path = tmp_path / "wardrobe_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    settings = Settings(env="test", data_dir=tmp_path, database_url=db_url)
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_seed_database_is_idempotent_and_complete(db_session: Session) -> None:
    first = seed_database(db_session)
    # Migration 9a4e2c7d8b already seeds Ethnic Wear (1 category + 8 subcategories).
    assert first.categories_created == 6
    assert first.subcategories_created == 27
    assert first.seasons_created == 5
    assert first.occasions_created == 8

    assert db_session.scalar(select(func.count()).select_from(Category)) == 7
    assert db_session.scalar(select(func.count()).select_from(Subcategory)) == 35

    second = seed_database(db_session)
    assert second.categories_created == 0
    assert second.subcategories_created == 0
    assert second.seasons_created == 0
    assert second.occasions_created == 0


def test_hierarchical_categories_and_subcategories(db_session: Session) -> None:
    root = Category(name="Custom Root", slug="custom-root")
    child = Category(name="Custom Child", slug="custom-child", parent=root)
    db_session.add_all([root, child])
    db_session.flush()

    assert child.parent_id == root.id
    assert child in root.children

    seed_database(db_session)
    tops = db_session.scalar(select(Category).where(Category.slug == "tops"))
    assert tops is not None
    sub_names = {sub.name for sub in tops.subcategories}
    assert sub_names == {"T-Shirts", "Shirts", "Polos", "Sweatshirts", "Hoodies", "Sweaters"}


def test_clothing_item_relationships_and_ai_metadata(db_session: Session) -> None:
    seed_database(db_session)
    tops = db_session.scalar(select(Category).where(Category.slug == "tops"))
    shirts = db_session.scalar(
        select(Subcategory).where(Subcategory.category_id == tops.id, Subcategory.slug == "shirts")
    )
    summer = db_session.scalar(select(Season).where(Season.slug == "summer"))
    spring = db_session.scalar(select(Season).where(Season.slug == "spring"))
    casual = db_session.scalar(select(Occasion).where(Occasion.slug == "casual"))
    formal = db_session.scalar(select(Occasion).where(Occasion.slug == "formal"))

    brand = Brand(name="Uniqlo", slug="uniqlo")
    item = ClothingItem(
        name="Navy Linen Shirt",
        description="Breathable relaxed fit shirt.",
        category=tops,
        subcategory=shirts,
        brand=brand,
        primary_color="Navy",
        secondary_color="White",
        pattern="Solid",
        fabric="Linen",
        fit="Relaxed",
        gender="Unisex",
        purchase_date=date(2026, 6, 15),
        purchase_price=Decimal("2499.00"),
        currency="INR",
        availability_status=AvailabilityStatus.AVAILABLE,
        ai_metadata={"tags": ["breathable"], "provider": None},
    )
    item.seasons.extend([spring, summer])
    item.occasions.extend([casual, formal])

    img_front = ClothingImage(
        file_path="originals/2026/12/front.jpg",
        original_filename="IMG_001.jpg",
        image_format="JPEG",
        file_size_bytes=2048000,
        width=3024,
        height=4032,
        image_type=ImageType.FRONT,
        is_primary=True,
    )
    img_back = ClothingImage(
        file_path="originals/2026/12/back.jpg",
        original_filename="IMG_002.jpg",
        image_format="JPEG",
        file_size_bytes=1950000,
        width=3024,
        height=4032,
        image_type=ImageType.BACK,
        is_primary=False,
    )
    item.images.extend([img_front, img_back])

    db_session.add(item)
    db_session.commit()

    # Reusable brand across multiple items
    second_item = ClothingItem(
        name="White Oxford Shirt",
        category=tops,
        subcategory=shirts,
        brand=brand,
        availability_status=AvailabilityStatus.IN_LAUNDRY,
    )
    db_session.add(second_item)
    db_session.commit()
    assert len(brand.clothing_items) == 2

    # Deleting an item cascades images and association rows without deleting taxonomy/brand
    item_id = item.id
    db_session.delete(item)
    db_session.commit()

    remaining_images = db_session.scalar(
        select(func.count()).select_from(ClothingImage).where(
            ClothingImage.clothing_item_id == item_id
        )
    )
    remaining_seasons = db_session.scalar(
        select(func.count()).select_from(clothing_item_seasons).where(
            clothing_item_seasons.c.clothing_item_id == item_id
        )
    )
    remaining_occasions = db_session.scalar(
        select(func.count()).select_from(clothing_item_occasions).where(
            clothing_item_occasions.c.clothing_item_id == item_id
        )
    )
    assert remaining_images == 0
    assert remaining_seasons == 0
    assert remaining_occasions == 0
    assert db_session.get(Brand, brand.id) is not None
    assert db_session.get(Season, summer.id) is not None


def test_only_one_primary_image_per_item(db_session: Session) -> None:
    seed_database(db_session)
    tops = db_session.scalar(select(Category).where(Category.slug == "tops"))
    item = ClothingItem(name="Test Tee", category=tops)
    db_session.add(item)
    db_session.flush()

    db_session.add(
        ClothingImage(
            clothing_item_id=item.id,
            file_path="originals/2026/12/p1.jpg",
            image_format="JPEG",
            file_size_bytes=1024,
            image_type=ImageType.FRONT,
            is_primary=True,
        )
    )
    db_session.flush()

    db_session.add(
        ClothingImage(
            clothing_item_id=item.id,
            file_path="originals/2026/12/p2.jpg",
            image_format="JPEG",
            file_size_bytes=1024,
            image_type=ImageType.BACK,
            is_primary=True,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_negative_purchase_price_rejected(db_session: Session) -> None:
    seed_database(db_session)
    tops = db_session.scalar(select(Category).where(Category.slug == "tops"))
    item = ClothingItem(
        name="Invalid Price Item",
        category=tops,
        purchase_price=Decimal("-10.00"),
    )
    db_session.add(item)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_invalid_currency_length_rejected(db_session: Session) -> None:
    seed_database(db_session)
    tops = db_session.scalar(select(Category).where(Category.slug == "tops"))
    item = ClothingItem(
        name="Invalid Currency Item",
        category=tops,
        currency="RUPEE",
    )
    db_session.add(item)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
