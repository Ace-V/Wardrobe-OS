"""ClothingImage ORM model storing metadata and relative filesystem paths."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import ImageType
from app.models.mixins import UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.models.clothing_item import ClothingItem


class ClothingImage(UUIDPrimaryKeyMixin, Base):
    """Metadata for a photograph stored on the local filesystem (no BLOBs in SQLite)."""

    __tablename__ = "clothing_images"
    __table_args__ = (
        UniqueConstraint("file_path", name="uq_clothing_images_file_path"),
        CheckConstraint("file_size_bytes > 0", name="file_size_positive"),
        CheckConstraint("width IS NULL OR width > 0", name="width_positive"),
        CheckConstraint("height IS NULL OR height > 0", name="height_positive"),
        Index("ix_clothing_images_item_id", "clothing_item_id"),
        Index(
            "uq_clothing_images_primary_per_item",
            "clothing_item_id",
            unique=True,
            sqlite_where=text("is_primary = 1"),
        ),
    )

    clothing_item_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("clothing_items.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Relative path under the configured media directory (e.g., "originals/2026/12/<id>.jpg")
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    image_format: Mapped[str] = mapped_column(String(16), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)

    image_type: Mapped[ImageType] = mapped_column(
        Enum(ImageType, name="image_type", native_enum=False),
        nullable=False,
        default=ImageType.FRONT,
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    # Reserved optional JSON slot for future AI-extracted image metadata
    ai_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    clothing_item: Mapped[ClothingItem] = relationship(
        "ClothingItem",
        back_populates="images",
    )
