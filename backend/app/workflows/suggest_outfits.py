"""Build a wardrobe snapshot and generate explainable outfit suggestions."""

from __future__ import annotations

from app.ai.provider import AIProvider
from app.ai.schemas import OutfitSuggestion, OutfitSuggestionRequest
from app.models import AvailabilityStatus, ClothingItem


def build_wardrobe_catalog(items: list[ClothingItem]) -> list[dict]:
    """Create a compact, stable catalog for the model and future job inspection."""
    return [
        {
            "id": item.id,
            "name": item.name,
            "category": item.category.name,
            "subcategory": item.subcategory.name if item.subcategory else None,
            "primary_color": item.primary_color,
            "secondary_color": item.secondary_color,
            "pattern": item.pattern,
            "fabric": item.fabric,
            "fit": item.fit,
            "seasons": [season.name for season in item.seasons],
            "occasions": [occasion.name for occasion in item.occasions],
        }
        for item in items
        if item.availability_status == AvailabilityStatus.AVAILABLE
    ]


class OutfitSuggestionWorkflow:
    def __init__(self, provider: AIProvider) -> None:
        self._provider = provider

    async def run(
        self,
        *,
        catalog: list[dict],
        request: OutfitSuggestionRequest,
    ) -> list[OutfitSuggestion]:
        if len(catalog) < 2:
            raise ValueError("At least two available wardrobe items are required.")
        suggestions = await self._provider.suggest_outfits(catalog=catalog, request=request)
        valid_ids = {item["id"] for item in catalog}
        for suggestion in suggestions:
            if any(item_id not in valid_ids for item_id in suggestion.item_ids):
                raise ValueError("AI suggested a wardrobe item that is not in the catalog.")
        return suggestions[: request.count]
