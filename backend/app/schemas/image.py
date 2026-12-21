"""Pydantic schemas for clothing image metadata and updates."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ImageType


class ClothingImageUpdate(BaseModel):
    """Partial metadata update for ``PATCH /api/v1/clothing/{item_id}/images/{image_id}``."""

    image_type: ImageType | None = None
    is_primary: bool | None = None


class ClothingImageResponse(BaseModel):
    """Public metadata for a clothing photograph (never exposes raw disk paths)."""

    id: str
    clothing_item_id: str
    original_filename: str | None = None
    image_format: str
    file_size_bytes: int
    width: int | None = None
    height: int | None = None
    image_type: ImageType
    is_primary: bool
    uploaded_at: datetime
    image_url: str = Field(description="API URL to fetch the original image.")
    thumbnail_url: str = Field(description="API URL to fetch the generated thumbnail.")
