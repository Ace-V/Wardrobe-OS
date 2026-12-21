"""Pydantic schemas for dashboard summary endpoints."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.clothing import ClothingItemSummary


class CategoryItemCount(BaseModel):
    category_id: str
    name: str
    slug: str
    item_count: int


class DashboardSummaryResponse(BaseModel):
    """Response payload for ``GET /api/v1/dashboard/summary``."""

    total_items: int
    total_categories: int
    category_counts: list[CategoryItemCount]
    recently_added: list[ClothingItemSummary]
    recently_updated: list[ClothingItemSummary]
    availability_distribution: dict[str, int]
