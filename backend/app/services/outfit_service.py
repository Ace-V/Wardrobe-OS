"""Application service for saved outfits and feedback."""

from __future__ import annotations

from app.core.exceptions import NotFoundError
from app.models.saved_outfit import SavedOutfit
from app.repositories.outfit_repository import OutfitRepository
from app.schemas.outfit import (
    OutfitFeedbackCreate,
    OutfitFeedbackResponse,
    SavedOutfitCreate,
    SavedOutfitResponse,
)


class OutfitService:
    def __init__(self, repository: OutfitRepository) -> None:
        self._repository = repository

    def create(
        self, payload: SavedOutfitCreate, *, owner_key: str | None = None
    ) -> SavedOutfitResponse:
        outfit = self._repository.create(
            SavedOutfit(owner_key=owner_key, **payload.model_dump())
        )
        return SavedOutfitResponse.model_validate(outfit, from_attributes=True)

    def list(self, *, owner_key: str | None = None) -> list[SavedOutfitResponse]:
        return [
            SavedOutfitResponse.model_validate(outfit, from_attributes=True)
            for outfit in self._repository.list(owner_key=owner_key)
        ]

    def add_feedback(
        self,
        outfit_id: str,
        payload: OutfitFeedbackCreate,
        *,
        owner_key: str | None = None,
    ) -> OutfitFeedbackResponse:
        if self._repository.get(outfit_id, owner_key=owner_key) is None:
            raise NotFoundError(
                f"Saved outfit '{outfit_id}' was not found.", code="OUTFIT_NOT_FOUND"
            )
        feedback = self._repository.upsert_feedback(
            outfit_id=outfit_id,
            owner_key=owner_key,
            rating=payload.rating,
            note=payload.note,
            signals=payload.signals,
        )
        return OutfitFeedbackResponse.model_validate(feedback, from_attributes=True)
