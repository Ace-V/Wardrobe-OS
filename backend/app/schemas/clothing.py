"""Pydantic schemas for clothing item CRUD, search, filtering, and sorting."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import AvailabilityStatus
from app.schemas.image import ClothingImageResponse
from app.schemas.taxonomy import (
    BrandBrief,
    CategoryBrief,
    OccasionResponse,
    SeasonResponse,
    SubcategoryBrief,
)

SortField = Literal["created_at", "updated_at", "name", "purchase_price", "purchase_date"]
SortOrder = Literal["asc", "desc"]


class ClothingItemBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category_id: str
    subcategory_id: str | None = None
    brand_id: str | None = None
    primary_color: str | None = Field(default=None, max_length=64)
    secondary_color: str | None = Field(default=None, max_length=64)
    pattern: str | None = Field(default=None, max_length=64)
    fabric: str | None = Field(default=None, max_length=120)
    fit: str | None = Field(default=None, max_length=64)
    gender: str | None = Field(default=None, max_length=32)
    purchase_date: date | None = None
    purchase_price: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    availability_status: AvailabilityStatus = AvailabilityStatus.AVAILABLE
    ai_metadata: dict[str, Any] | None = None
    season_ids: list[str] = Field(default_factory=list)
    occasion_ids: list[str] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Name cannot be blank.")
        return stripped

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper()


class ClothingItemCreate(ClothingItemBase):
    """Payload for ``POST /api/v1/clothing``."""


class ClothingItemUpdate(ClothingItemBase):
    """Full replacement payload for ``PUT /api/v1/clothing/{item_id}``."""


class ClothingItemPatch(BaseModel):
    """Partial update payload for ``PATCH /api/v1/clothing/{item_id}``."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category_id: str | None = None
    subcategory_id: str | None = None
    brand_id: str | None = None
    primary_color: str | None = Field(default=None, max_length=64)
    secondary_color: str | None = Field(default=None, max_length=64)
    pattern: str | None = Field(default=None, max_length=64)
    fabric: str | None = Field(default=None, max_length=120)
    fit: str | None = Field(default=None, max_length=64)
    gender: str | None = Field(default=None, max_length=32)
    purchase_date: date | None = None
    purchase_price: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    availability_status: AvailabilityStatus | None = None
    ai_metadata: dict[str, Any] | None = None
    season_ids: list[str] | None = None
    occasion_ids: list[str] | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Name cannot be blank.")
        return stripped

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().upper()


class ClothingItemSummary(BaseModel):
    """Compact representation used in paginated lists and dashboard summaries."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    category: CategoryBrief
    subcategory: SubcategoryBrief | None = None
    brand: BrandBrief | None = None
    primary_color: str | None = None
    secondary_color: str | None = None
    availability_status: AvailabilityStatus
    purchase_date: date | None = None
    purchase_price: Decimal | None = None
    currency: str
    primary_image: ClothingImageResponse | None = None
    seasons: list[SeasonResponse] = Field(default_factory=list)
    occasions: list[OccasionResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ClothingItemResponse(BaseModel):
    """Full clothing item representation returned by detail/create/update endpoints."""

    id: str
    name: str
    description: str | None = None
    category: CategoryBrief
    subcategory: SubcategoryBrief | None = None
    brand: BrandBrief | None = None
    primary_color: str | None = None
    secondary_color: str | None = None
    pattern: str | None = None
    fabric: str | None = None
    fit: str | None = None
    gender: str | None = None
    purchase_date: date | None = None
    purchase_price: Decimal | None = None
    currency: str
    availability_status: AvailabilityStatus
    ai_metadata: dict[str, Any] | None = None
    images: list[ClothingImageResponse] = Field(default_factory=list)
    seasons: list[SeasonResponse] = Field(default_factory=list)
    occasions: list[OccasionResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
