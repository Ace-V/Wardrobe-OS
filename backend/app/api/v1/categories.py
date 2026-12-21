"""Hierarchical category read endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_taxonomy_service
from app.schemas.taxonomy import CategoryResponse
from app.services.taxonomy_service import TaxonomyService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get(
    "",
    response_model=list[CategoryResponse],
    summary="List categories hierarchically with subcategories",
)
def list_categories(
    service: Annotated[TaxonomyService, Depends(get_taxonomy_service)],
) -> list[CategoryResponse]:
    return service.list_categories()


@router.get(
    "/{category_id}",
    response_model=CategoryResponse,
    summary="Get a category with its subcategories and child categories",
)
def get_category(
    category_id: str,
    service: Annotated[TaxonomyService, Depends(get_taxonomy_service)],
) -> CategoryResponse:
    return service.get_category(category_id)
