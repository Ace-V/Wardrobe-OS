"""Saved outfit and feedback endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owner_key
from app.repositories.outfit_repository import OutfitRepository
from app.schemas.outfit import (
    OutfitFeedbackCreate,
    OutfitFeedbackResponse,
    SavedOutfitCreate,
    SavedOutfitResponse,
)
from app.services.outfit_service import OutfitService

router = APIRouter(prefix="/outfits", tags=["outfits"])


def get_outfit_service(db: Annotated[Session, Depends(get_db)]) -> OutfitService:
    return OutfitService(OutfitRepository(db))


@router.post("", response_model=SavedOutfitResponse, status_code=status.HTTP_201_CREATED)
def save_outfit(
    payload: SavedOutfitCreate,
    service: Annotated[OutfitService, Depends(get_outfit_service)],
    owner_key: Annotated[str | None, Depends(get_owner_key)],
) -> SavedOutfitResponse:
    return service.create(payload, owner_key=owner_key)


@router.get("", response_model=list[SavedOutfitResponse])
def list_saved_outfits(
    service: Annotated[OutfitService, Depends(get_outfit_service)],
    owner_key: Annotated[str | None, Depends(get_owner_key)],
) -> list[SavedOutfitResponse]:
    return service.list(owner_key=owner_key)


@router.post(
    "/{outfit_id}/feedback",
    response_model=OutfitFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_outfit_feedback(
    outfit_id: str,
    payload: OutfitFeedbackCreate,
    service: Annotated[OutfitService, Depends(get_outfit_service)],
    owner_key: Annotated[str | None, Depends(get_owner_key)],
) -> OutfitFeedbackResponse:
    return service.add_feedback(outfit_id, payload, owner_key=owner_key)
