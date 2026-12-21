"""Taxonomy and reference entities: Category, Subcategory, Brand, Season, Occasion."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.associations import clothing_item_occasions, clothing_item_seasons
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.clothing_item import ClothingItem


class Category(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Top-level or nested clothing category supporting hierarchical trees."""

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_categories_slug"),
        Index(
            "uq_categories_parent_name",
            "parent_id",
            "name",
            unique=True,
            sqlite_where=text("parent_id IS NOT NULL"),
        ),
        Index(
            "uq_categories_root_name",
            "name",
            unique=True,
            sqlite_where=text("parent_id IS NULL"),
        ),
        Index("ix_categories_parent_sort", "parent_id", "sort_order"),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=True,
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Hierarchical self-relationship
    parent: Mapped[Category | None] = relationship(
        "Category",
        remote_side="Category.id",
        back_populates="children",
    )
    children: Mapped[list[Category]] = relationship(
        "Category",
        back_populates="parent",
        order_by="Category.sort_order",
    )

    subcategories: Mapped[list[Subcategory]] = relationship(
        "Subcategory",
        back_populates="category",
        cascade="all, delete-orphan",
        order_by="Subcategory.sort_order",
    )
    clothing_items: Mapped[list[ClothingItem]] = relationship(
        "ClothingItem",
        back_populates="category",
    )


class Subcategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Specific garment subcategory belonging to a parent Category."""

    __tablename__ = "subcategories"
    __table_args__ = (
        UniqueConstraint("category_id", "slug", name="uq_subcategories_category_slug"),
        UniqueConstraint("category_id", "name", name="uq_subcategories_category_name"),
        Index("ix_subcategories_category_sort", "category_id", "sort_order"),
    )

    category_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    category: Mapped[Category] = relationship("Category", back_populates="subcategories")
    clothing_items: Mapped[list[ClothingItem]] = relationship(
        "ClothingItem",
        back_populates="subcategory",
    )


class Brand(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Reusable clothing brand or maker entity."""

    __tablename__ = "brands"
    __table_args__ = (
        UniqueConstraint("name", name="uq_brands_name"),
        UniqueConstraint("slug", name="uq_brands_slug"),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    clothing_items: Mapped[list[ClothingItem]] = relationship(
        "ClothingItem",
        back_populates="brand",
    )


class Season(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Season classification (many-to-many with ClothingItem)."""

    __tablename__ = "seasons"
    __table_args__ = (
        UniqueConstraint("name", name="uq_seasons_name"),
        UniqueConstraint("slug", name="uq_seasons_slug"),
    )

    name: Mapped[str] = mapped_column(String(64), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    clothing_items: Mapped[list[ClothingItem]] = relationship(
        "ClothingItem",
        secondary=clothing_item_seasons,
        back_populates="seasons",
    )


class Occasion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Occasion classification (many-to-many with ClothingItem)."""

    __tablename__ = "occasions"
    __table_args__ = (
        UniqueConstraint("name", name="uq_occasions_name"),
        UniqueConstraint("slug", name="uq_occasions_slug"),
    )

    name: Mapped[str] = mapped_column(String(64), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    clothing_items: Mapped[list[ClothingItem]] = relationship(
        "ClothingItem",
        secondary=clothing_item_occasions,
        back_populates="occasions",
    )
