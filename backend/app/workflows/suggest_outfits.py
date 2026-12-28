"""Build a wardrobe snapshot and generate explainable outfit suggestions."""

from __future__ import annotations

from app.ai.provider import AIProvider
from app.ai.schemas import OutfitSuggestion, OutfitSuggestionRequest
from app.core.exceptions import AppError
from app.models import AvailabilityStatus, ClothingItem


class OutfitSuggestionError(AppError):
    """Structured error raised when outfit suggestions fail validation."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "AI_OUTFIT_INVALID",
        status_code: int = 422,
    ) -> None:
        super().__init__(message, code=code, status_code=status_code)


def _classify_category_slot(category_name: str | None) -> str:
    """Map a category label into a broad compatibility slot."""
    name = (category_name or "").strip().lower()
    if any(token in name for token in ("bottom", "trouser", "pant", "jean", "short", "skirt")):
        return "bottom"
    if any(token in name for token in ("footwear", "shoe", "boot", "sandal", "sneaker", "slipper")):
        return "footwear"
    if any(token in name for token in ("outerwear", "jacket", "coat", "blazer", "overshirt")):
        return "outerwear"
    if any(token in name for token in ("accessor", "watch", "belt", "bag", "cap", "sunglass")):
        return "accessory"
    if "dress" in name:
        return "dress"
    if "ethnic" in name:
        return "ethnic"
    if "top" in name:
        return "top"
    return "other"


def _validate_suggestion(
    suggestion: OutfitSuggestion,
    catalog_by_id: dict[str, dict],
) -> None:
    """Verify item existence, uniqueness, and basic outfit category compatibility."""
    seen: set[str] = set()
    for item_id in suggestion.item_ids:
        if item_id not in catalog_by_id:
            raise OutfitSuggestionError(
                f"AI suggested wardrobe item '{item_id}' that is not in the catalog.",
                code="AI_INVALID_ITEM_ID",
                status_code=422,
            )
        if item_id in seen:
            raise OutfitSuggestionError(
                f"AI suggested duplicate item '{item_id}' in outfit '{suggestion.title}'.",
                code="AI_DUPLICATE_ITEM_ID",
                status_code=422,
            )
        seen.add(item_id)

    slots = [_classify_category_slot(catalog_by_id[item_id].get("category")) for item_id in seen]
    non_accessories = [slot for slot in slots if slot != "accessory"]
    if not non_accessories:
        raise OutfitSuggestionError(
            f"Outfit '{suggestion.title}' contains only accessories and no clothing items.",
            code="AI_OUTFIT_INCOMPLETE",
            status_code=422,
        )
    if slots.count("bottom") > 1:
        raise OutfitSuggestionError(
            f"Outfit '{suggestion.title}' combines multiple bottoms.",
            code="AI_OUTFIT_INCOMPATIBLE",
            status_code=422,
        )
    if slots.count("footwear") > 1:
        raise OutfitSuggestionError(
            f"Outfit '{suggestion.title}' combines multiple footwear items.",
            code="AI_OUTFIT_INCOMPATIBLE",
            status_code=422,
        )
    if "dress" in slots and "bottom" in slots:
        raise OutfitSuggestionError(
            f"Outfit '{suggestion.title}' combines a dress with a bottom.",
            code="AI_OUTFIT_INCOMPATIBLE",
            status_code=422,
        )
    if slots.count("top") > 1 and not any(s in slots for s in ("bottom", "dress", "ethnic")):
        raise OutfitSuggestionError(
            f"Outfit '{suggestion.title}' combines multiple tops without a bottom or dress.",
            code="AI_OUTFIT_INCOMPLETE",
            status_code=422,
        )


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
            raise OutfitSuggestionError(
                "At least two available wardrobe items are required.",
                code="AI_WARDROBE_TOO_SMALL",
                status_code=409,
            )
        suggestions = await self._provider.suggest_outfits(catalog=catalog, request=request)
        if not suggestions:
            raise OutfitSuggestionError(
                "AI did not return any outfit suggestions.",
                code="AI_OUTFIT_EMPTY",
                status_code=422,
            )
        catalog_by_id = {item["id"]: item for item in catalog}
        for suggestion in suggestions:
            _validate_suggestion(suggestion, catalog_by_id)
        return suggestions[: request.count]
