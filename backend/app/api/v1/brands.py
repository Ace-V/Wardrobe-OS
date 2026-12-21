"""Brand management endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_taxonomy_service
from app.schemas.taxonomy import BrandCreate, BrandResponse, BrandUpdate
from app.services.taxonomy_service import TaxonomyService

router = APIRouter(prefix="/brands", tags=["brands"])


@router.get(
    "",
    response_model=list[BrandResponse],
    summary="List reusable brands",
)
def list_brands(
    service: Annotated[TaxonomyService, Depends(get_taxonomy_service)],
    q: Annotated[str | None, Query(description="Filter brands by name substring.")] = None,
) -> list[BrandResponse]:
    return service.list_brands(query=q)


@router.post(
    "",
    response_model=BrandResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a brand (duplicates prevented)",
)
def create_brand(
    payload: BrandCreate,
    service: Annotated[TaxonomyService, Depends(get_taxonomy_service)],
) -> BrandResponse:
    return service.create_brand(payload)


@router.put(
    "/{brand_id}",
    response_model=BrandResponse,
    summary="Update a brand",
)
def update_brand(
    brand_id: str,
    payload: BrandUpdate,
    service: Annotated[TaxonomyService, Depends(get_taxonomy_service)],
) -> BrandResponse:
    return service.update_brand(brand_id, payload)


@router.delete(
    "/{brand_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a brand",
)
def delete_brand(
    brand_id: str,
    service: Annotated[TaxonomyService, Depends(get_taxonomy_service)],
) -> Response:
    service.delete_brand(brand_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
