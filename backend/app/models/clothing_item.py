"""ClothingItem ORM model representing a physical garment or accessory."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.associations import clothing_item_occasions, clothing_item_seasons
from app.models.enums import AvailabilityStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.clothing_image import ClothingImage
    from app.models.taxonomy import Brand, Category, Occasion, Season, Subcategory


class ClothingItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Core entity representing a single physical clothing item (or pair)."""

    __tablename__ = "clothing_items"
    __table_args__ = (
        CheckConstraint(
            "purchase_price IS NULL OR purchase_price >= 0",
            name="purchase_price_non_negative",
        ),
        CheckConstraint(
            "length(currency) = 3",
            name="currency_iso3",
        ),
        Index("ix_clothing_items_category_id", "category_id"),
        Index("ix_clothing_items_subcategory_id", "subcategory_id"),
        Index("ix_clothing_items_brand_id", "brand_id"),
        Index("ix_clothing_items_availability_status", "availability_status"),
        Index("ix_clothing_items_primary_color", "primary_color"),
        Index("ix_clothing_items_purchase_date", "purchase_date"),
        Index("ix_clothing_items_created_at", "created_at"),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    category_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    subcategory_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("subcategories.id", ondelete="SET NULL"),
        nullable=True,
    )
    brand_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("brands.id", ondelete="SET NULL"),
        nullable=True,
    )

    primary_color: Mapped[str | None] = mapped_column(String(64), nullable=True)
    secondary_color: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pattern: Mapped[str | None] = mapped_column(String(64), nullable=True)
    fabric: Mapped[str | None] = mapped_column(String(120), nullable=True)
    fit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    gender: Mapped[str | None] = mapped_column(String(32), nullable=True)

    purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")

    availability_status: Mapped[AvailabilityStatus] = mapped_column(
        Enum(AvailabilityStatus, name="availability_status", native_enum=False),
        nullable=False,
        default=AvailabilityStatus.AVAILABLE,
    )

    # Reserved structured JSON slot for future optional AI-generated metadata
    # (e.g., tags, detected attributes, provider/model provenance) without schema churn.
    ai_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # Relationships
    category: Mapped[Category] = relationship("Category", back_populates="clothing_items")
    subcategory: Mapped[Subcategory | None] = relationship(
        "Subcategory",
        back_populates="clothing_items",
    )
    brand: Mapped[Brand | None] = relationship("Brand", back_populates="clothing_items")

    images: Mapped[list[ClothingImage]] = relationship(
        "ClothingImage",
        back_populates="clothing_item",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ClothingImage.uploaded_at",
    )
    seasons: Mapped[list[Season]] = relationship(
        "Season",
        secondary=clothing_item_seasons,
        back_populates="clothing_items",
    )
    occasions: Mapped[list[Occasion]] = relationship(
        "Occasion",
        secondary=clothing_item_occasions,
        back_populates="clothing_items",
    )
