"""Provider abstraction so workflows are not coupled to a model vendor."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.ai.schemas import (
    ClothingAnalysis,
    EventAnalysis,
    OutfitSuggestion,
    OutfitSuggestionRequest,
)


class AIProvider(Protocol):
    async def analyze_clothing_image(
        self, image_path: Path, *, taxonomy: list[dict] | None = None
    ) -> ClothingAnalysis: ...

    async def parse_event_request(self, text: str) -> EventAnalysis: ...

    async def suggest_outfits(
        self,
        *,
        catalog: list[dict],
        request: OutfitSuggestionRequest,
    ) -> list[OutfitSuggestion]: ...
