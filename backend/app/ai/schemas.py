"""Validated contracts between AI models and the application."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ClothingAnalysis(BaseModel):
    """The only shape the clothing vision model is allowed to return."""

    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category: str = Field(min_length=1, max_length=100)
    subcategory: str | None = Field(default=None, max_length=100)
    brand: str | None = Field(default=None, max_length=120)
    primary_color: str | None = Field(default=None, max_length=64)
    secondary_color: str | None = Field(default=None, max_length=64)
    pattern: str | None = Field(default=None, max_length=64)
    fabric: str | None = Field(default=None, max_length=120)
    fit: str | None = Field(default=None, max_length=64)
    gender: str | None = Field(default=None, max_length=32)
    formality_level: int | None = Field(default=None, ge=1, le=5)
    warmth_level: int | None = Field(default=None, ge=1, le=5)
    clothing_role: str | None = Field(default=None, max_length=32)
    layer_role: str | None = Field(default=None, max_length=32)
    style_tags: list[str] = Field(default_factory=list, max_length=12)
    weather_tags: list[str] = Field(default_factory=list, max_length=12)
    season_tags: list[str] = Field(default_factory=list, max_length=8)
    occasion_tags: list[str] = Field(default_factory=list, max_length=12)
    confidence: dict[str, float] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class EventAnalysis(BaseModel):
    occasion: str = Field(min_length=1, max_length=100)
    formality_level: int | None = Field(default=None, ge=1, le=5)
    style: str | None = None
    weather_required: bool = False
    preferred_colors: list[str] = Field(default_factory=list)
    avoided_colors: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class OutfitSuggestionRequest(BaseModel):
    """User constraints for generating outfit suggestions."""

    occasion: str | None = Field(default=None, max_length=100)
    weather: str | None = Field(default=None, max_length=100)
    style: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=500)
    count: int = Field(default=3, ge=1, le=5)


class OutfitSuggestion(BaseModel):
    """One explainable outfit assembled from existing wardrobe item IDs."""

    title: str = Field(min_length=1, max_length=160)
    item_ids: list[str] = Field(min_length=2, max_length=8)
    rationale: str = Field(min_length=1, max_length=600)
    occasion_fit: str | None = Field(default=None, max_length=200)
    weather_fit: str | None = Field(default=None, max_length=200)
    confidence: float = Field(ge=0, le=1)


class OutfitSuggestionResult(BaseModel):
    """Validated result returned by the outfit suggestion workflow."""

    request: OutfitSuggestionRequest
    suggestions: list[OutfitSuggestion] = Field(min_length=1, max_length=5)


class AIJobResponse(BaseModel):
    id: str
    job_type: str
    status: str
    attempts: int
    error_message: str | None = None
    result: dict | None = None
    created_at: str
    completed_at: str | None = None


class ApplyClothingAnalysisResponse(BaseModel):
    """Consistent response contract for applying a clothing analysis job."""

    item_id: str
    already_applied: bool
    item: dict | None = None
