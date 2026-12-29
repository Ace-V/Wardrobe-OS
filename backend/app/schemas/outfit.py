"""Schemas for saved outfits and recommendation feedback."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class SavedOutfitCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    item_ids: list[str] = Field(min_length=2, max_length=8)
    rationale: str = Field(min_length=1, max_length=600)
    occasion_fit: str | None = Field(default=None, max_length=200)
    weather_fit: str | None = Field(default=None, max_length=200)
    occasion: str | None = Field(default=None, max_length=100)
    confidence: float = Field(ge=0, le=1)


class SavedOutfitResponse(SavedOutfitCreate):
    id: str
    source: str
    created_at: datetime
    updated_at: datetime


class OutfitFeedbackCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    note: str | None = Field(default=None, max_length=500)
    signals: dict[str, bool] | None = None


class OutfitFeedbackResponse(OutfitFeedbackCreate):
    id: str
    outfit_id: str
    created_at: datetime
    updated_at: datetime
