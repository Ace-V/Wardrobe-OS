"""Clothing image upload, listing, update, replacement, and deletion endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status

from app.api.deps import get_image_service
from app.models.enums import ImageType
from app.schemas.image import ClothingImageResponse, ClothingImageUpdate
from app.services.image_service import ImageService

router = APIRouter(prefix="/clothing/{item_id}/images", tags=["images"])


@router.post(
    "",
    response_model=ClothingImageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a photograph for a clothing item",
)
async def upload_clothing_image(
    item_id: str,
    service: Annotated[ImageService, Depends(get_image_service)],
    file: Annotated[UploadFile, File(description="JPEG, PNG, or WebP image file.")],
    image_type: Annotated[ImageType, Form()] = ImageType.FRONT,
    is_primary: Annotated[bool | None, Form()] = None,
) -> ClothingImageResponse:
    return await service.upload_image(
        item_id,
        file,
        image_type=image_type,
        is_primary=is_primary,
    )


@router.get(
    "",
    response_model=list[ClothingImageResponse],
    summary="List photographs for a clothing item",
)
def list_clothing_images(
    item_id: str,
    service: Annotated[ImageService, Depends(get_image_service)],
) -> list[ClothingImageResponse]:
    return service.list_images(item_id)


@router.patch(
    "/{image_id}",
    response_model=ClothingImageResponse,
    summary="Update image type or promote primary image",
)
def update_clothing_image(
    item_id: str,
    image_id: str,
    payload: ClothingImageUpdate,
    service: Annotated[ImageService, Depends(get_image_service)],
) -> ClothingImageResponse:
    return service.update_image(item_id, image_id, payload)


@router.put(
    "/{image_id}",
    response_model=ClothingImageResponse,
    summary="Replace an existing photograph for a clothing item",
)
async def replace_clothing_image(
    item_id: str,
    image_id: str,
    service: Annotated[ImageService, Depends(get_image_service)],
    file: Annotated[UploadFile, File(description="Replacement JPEG, PNG, or WebP image file.")],
    image_type: Annotated[ImageType | None, Form()] = None,
    is_primary: Annotated[bool | None, Form()] = None,
) -> ClothingImageResponse:
    return await service.replace_image(
        item_id,
        image_id,
        file,
        image_type=image_type,
        is_primary=is_primary,
    )


@router.delete(
    "/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a photograph and its thumbnail",
)
def delete_clothing_image(
    item_id: str,
    image_id: str,
    service: Annotated[ImageService, Depends(get_image_service)],
) -> Response:
    service.delete_image(item_id, image_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
