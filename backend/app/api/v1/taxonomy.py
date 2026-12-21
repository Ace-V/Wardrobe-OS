"""Season and occasion taxonomy read endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_taxonomy_service
from app.schemas.taxonomy import OccasionResponse, SeasonResponse
from app.services.taxonomy_service import TaxonomyService

router = APIRouter(tags=["taxonomy"])


@router.get(
    "/seasons",
    response_model=list[SeasonResponse],
    summary="List available seasons",
)
def list_seasons(
    service: Annotated[TaxonomyService, Depends(get_taxonomy_service)],
) -> list[SeasonResponse]:
    return service.list_seasons()


@router.get(
    "/occasions",
    response_model=list[OccasionResponse],
    summary="List available occasions",
)
def list_occasions(
    service: Annotated[TaxonomyService, Depends(get_taxonomy_service)],
) -> list[OccasionResponse]:
    return service.list_occasions()
