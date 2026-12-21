"""Safe media delivery endpoints serving images and thumbnails by ID."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.api.deps import get_image_service
from app.services.image_service import ImageService

router = APIRouter(prefix="/media", tags=["media"])


@router.get(
    "/{image_id}/{variant}",
    summary="Serve stored image original or generated thumbnail",
    responses={200: {"content": {"image/*": {}}}},
)
def serve_media(
    image_id: str,
    variant: Literal["original", "thumb"],
    service: Annotated[ImageService, Depends(get_image_service)],
) -> FileResponse:
    file_path, media_type = service.resolve_media_file(image_id, variant)
    return FileResponse(
        path=file_path,
        media_type=media_type,
        headers={
            "Cache-Control": "private, max-age=3600, must-revalidate",
            "X-Content-Type-Options": "nosniff",
        },
    )
