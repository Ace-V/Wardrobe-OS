"""Clothing item CRUD, search, filter, sort, and pagination endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_clothing_service
from app.models.enums import AvailabilityStatus
from app.schemas.clothing import (
    ClothingItemCreate,
    ClothingItemPatch,
    ClothingItemResponse,
    ClothingItemSummary,
    ClothingItemUpdate,
    SortField,
    SortOrder,
)
from app.schemas.common import PaginatedResponse
from app.services.clothing_service import ClothingService

router = APIRouter(prefix="/clothing", tags=["clothing"])


@router.post(
    "",
    response_model=ClothingItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a clothing item",
)
def create_clothing_item(
    payload: ClothingItemCreate,
    service: Annotated[ClothingService, Depends(get_clothing_service)],
) -> ClothingItemResponse:
    return service.create_item(payload)


@router.get(
    "",
    response_model=PaginatedResponse[ClothingItemSummary],
    summary="List, search, filter, and sort clothing items",
)
def list_clothing_items(
    service: Annotated[ClothingService, Depends(get_clothing_service)],
    q: Annotated[str | None, Query(description="Search by clothing name.")] = None,
    category_id: Annotated[str | None, Query(description="Filter by category ID.")] = None,
    subcategory_id: Annotated[str | None, Query(description="Filter by subcategory ID.")] = None,
    brand_id: Annotated[str | None, Query(description="Filter by brand ID.")] = None,
    color: Annotated[
        str | None, Query(description="Filter by primary or secondary colour.")
    ] = None,
    season_id: Annotated[str | None, Query(description="Filter by season ID.")] = None,
    occasion_id: Annotated[str | None, Query(description="Filter by occasion ID.")] = None,
    availability_status: Annotated[
        AvailabilityStatus | None, Query(description="Filter by availability status.")
    ] = None,
    sort_by: Annotated[SortField, Query(description="Field to sort by.")] = "created_at",
    sort_order: Annotated[SortOrder, Query(description="Sort direction.")] = "desc",
    page: Annotated[int, Query(ge=1, description="Page number (1-indexed).")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page.")] = 20,
) -> PaginatedResponse[ClothingItemSummary]:
    return service.list_items(
        q=q,
        category_id=category_id,
        subcategory_id=subcategory_id,
        brand_id=brand_id,
        color=color,
        season_id=season_id,
        occasion_id=occasion_id,
        availability_status=availability_status,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{item_id}",
    response_model=ClothingItemResponse,
    summary="Get a single clothing item",
)
def get_clothing_item(
    item_id: str,
    service: Annotated[ClothingService, Depends(get_clothing_service)],
) -> ClothingItemResponse:
    return service.get_item(item_id)


@router.put(
    "/{item_id}",
    response_model=ClothingItemResponse,
    summary="Replace a clothing item",
)
def update_clothing_item(
    item_id: str,
    payload: ClothingItemUpdate,
    service: Annotated[ClothingService, Depends(get_clothing_service)],
) -> ClothingItemResponse:
    return service.update_item(item_id, payload)


@router.patch(
    "/{item_id}",
    response_model=ClothingItemResponse,
    summary="Partially update a clothing item",
)
def patch_clothing_item(
    item_id: str,
    payload: ClothingItemPatch,
    service: Annotated[ClothingService, Depends(get_clothing_service)],
) -> ClothingItemResponse:
    return service.patch_item(item_id, payload)


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a clothing item and its images",
)
def delete_clothing_item(
    item_id: str,
    service: Annotated[ClothingService, Depends(get_clothing_service)],
) -> Response:
    service.delete_item(item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
