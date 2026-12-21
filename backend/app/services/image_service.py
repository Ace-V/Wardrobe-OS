"""Service for clothing image validation, local per-item storage, and thumbnails."""

from __future__ import annotations

import io
import logging
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.exceptions import (
    BadRequestError,
    NotFoundError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
)
from app.core.storage import StorageConfig
from app.models import ClothingImage, ImageType
from app.repositories.clothing_repository import ClothingRepository
from app.repositories.image_repository import ImageRepository
from app.schemas.image import ClothingImageResponse, ClothingImageUpdate
from app.utils.paths import PathTraversalError

logger = logging.getLogger(__name__)

# Guard against decompression bomb attacks on untrusted uploads
Image.MAX_IMAGE_PIXELS = 40_000_000

_FORMAT_SPECS: dict[str, tuple[str, str]] = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}

_ALLOWED_CONTENT_TYPES = frozenset({"image/jpeg", "image/jpg", "image/png", "image/webp"})


def to_image_response(
    image: ClothingImage, api_v1_prefix: str = "/api/v1"
) -> ClothingImageResponse:
    """Convert an ORM ClothingImage into a public DTO without raw filesystem paths."""
    return ClothingImageResponse(
        id=image.id,
        clothing_item_id=image.clothing_item_id,
        original_filename=image.original_filename,
        image_format=image.image_format,
        file_size_bytes=image.file_size_bytes,
        width=image.width,
        height=image.height,
        image_type=image.image_type,
        is_primary=image.is_primary,
        uploaded_at=image.uploaded_at,
        image_url=f"{api_v1_prefix}/media/{image.id}/original",
        thumbnail_url=f"{api_v1_prefix}/media/{image.id}/thumb",
    )


def _atomic_write_bytes(target_path: Path, data: bytes) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_suffix(f"{target_path.suffix}.tmp.{uuid.uuid4().hex}")
    try:
        with open(tmp_path, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def _original_rel_path(item_id: str, image_id: str, ext: str) -> str:
    return f"{item_id}/original/{image_id}{ext}"


def _thumbnail_rel_path(item_id: str, image_id: str) -> str:
    return f"{item_id}/thumbnails/{image_id}.webp"


def _prune_empty_dir(directory: Path, stop_at: Path) -> None:
    """Remove empty parent directories up to (but not including) ``stop_at``."""
    resolved_stop = stop_at.resolve()
    current = directory.resolve()
    while current != resolved_stop and current.is_relative_to(resolved_stop):
        try:
            current.rmdir()
        except OSError:
            break
        current = current.parent


class ImageService:
    """Handles multipart image uploads, replacement, Pillow processing, and safe media delivery."""

    def __init__(
        self,
        image_repo: ImageRepository,
        clothing_repo: ClothingRepository,
        storage: StorageConfig,
        api_v1_prefix: str = "/api/v1",
    ) -> None:
        self._image_repo = image_repo
        self._clothing_repo = clothing_repo
        self._storage = storage
        self._api_v1_prefix = api_v1_prefix

    def _ensure_item_exists(self, item_id: str) -> None:
        if self._clothing_repo.get_by_id(item_id) is None:
            raise NotFoundError(f"Clothing item '{item_id}' was not found.", code="ITEM_NOT_FOUND")

    def _get_item_image_or_404(self, item_id: str, image_id: str) -> ClothingImage:
        self._ensure_item_exists(item_id)
        image = self._image_repo.get_for_item(item_id, image_id)
        if image is None:
            raise NotFoundError(
                f"Image '{image_id}' was not found for clothing item '{item_id}'.",
                code="IMAGE_NOT_FOUND",
            )
        return image

    async def _read_upload_bounded(self, upload: UploadFile) -> bytes:
        max_bytes = self._storage.max_upload_bytes
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = await upload.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise PayloadTooLargeError(
                    f"File exceeds maximum allowed size of {max_bytes} bytes."
                )
            chunks.append(chunk)
        if total == 0:
            raise BadRequestError("Uploaded file is empty.", code="INVALID_IMAGE_FILE")
        return b"".join(chunks)

    def _validate_and_create_thumbnail(self, raw_bytes: bytes) -> tuple[str, str, int, int, bytes]:
        """Validate image bytes using Pillow and return (format, ext, width, height, thumb_webp)."""
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                img_format = (img.format or "").upper()
                if img_format not in _FORMAT_SPECS:
                    raise UnsupportedMediaTypeError(
                        "Only JPEG, PNG, and WebP images are supported."
                    )
                ext, _mime = _FORMAT_SPECS[img_format]
                normalized = ImageOps.exif_transpose(img)
                width, height = normalized.size

                thumb = normalized.copy()
                thumb.thumbnail(
                    (self._storage.thumb_max_size, self._storage.thumb_max_size),
                    Image.Resampling.LANCZOS,
                )
                if thumb.mode not in ("RGB", "RGBA"):
                    thumb = thumb.convert("RGB")
                buffer = io.BytesIO()
                thumb.save(buffer, format="WEBP", quality=80, method=4)
                return img_format, ext, width, height, buffer.getvalue()
        except UnsupportedMediaTypeError:
            raise
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise UnsupportedMediaTypeError("Uploaded file is not a valid image.") from exc

    async def upload_image(
        self,
        item_id: str,
        upload: UploadFile,
        *,
        image_type: ImageType = ImageType.FRONT,
        is_primary: bool | None = None,
    ) -> ClothingImageResponse:
        self._ensure_item_exists(item_id)

        if upload.content_type and upload.content_type.lower() not in _ALLOWED_CONTENT_TYPES:
            raise UnsupportedMediaTypeError(
                f"Unsupported content type '{upload.content_type}'. Allowed: JPEG, PNG, WebP."
            )

        raw_bytes = await self._read_upload_bounded(upload)
        img_format, ext, width, height, thumb_bytes = self._validate_and_create_thumbnail(raw_bytes)

        self._storage.ensure_directories()

        image_id = str(uuid.uuid4())
        now = datetime.now(tz=UTC)
        original_rel_path = _original_rel_path(item_id, image_id, ext)
        thumb_rel_path = _thumbnail_rel_path(item_id, image_id)

        original_abs = self._storage.resolve_media_path(original_rel_path)
        thumb_abs = self._storage.resolve_media_path(thumb_rel_path)

        has_existing = self._image_repo.has_images(item_id)
        make_primary = (not has_existing) if is_primary is None else is_primary
        demote_existing = make_primary and has_existing

        safe_filename = Path(upload.filename).name if upload.filename else None

        _atomic_write_bytes(original_abs, raw_bytes)
        try:
            _atomic_write_bytes(thumb_abs, thumb_bytes)
            image = ClothingImage(
                id=image_id,
                clothing_item_id=item_id,
                file_path=original_rel_path,
                original_filename=safe_filename,
                image_format=img_format,
                file_size_bytes=len(raw_bytes),
                width=width,
                height=height,
                image_type=image_type,
                is_primary=make_primary,
                uploaded_at=now,
            )
            created = self._image_repo.create(image, demote_existing_primary=demote_existing)
        except Exception:
            original_abs.unlink(missing_ok=True)
            thumb_abs.unlink(missing_ok=True)
            _prune_empty_dir(original_abs.parent, self._storage.media_dir)
            _prune_empty_dir(thumb_abs.parent, self._storage.media_dir)
            raise

        return to_image_response(created, self._api_v1_prefix)

    async def replace_image(
        self,
        item_id: str,
        image_id: str,
        upload: UploadFile,
        *,
        image_type: ImageType | None = None,
        is_primary: bool | None = None,
    ) -> ClothingImageResponse:
        """Replace an existing image's binary file (and optionally metadata) atomically."""
        image = self._get_item_image_or_404(item_id, image_id)

        if upload.content_type and upload.content_type.lower() not in _ALLOWED_CONTENT_TYPES:
            raise UnsupportedMediaTypeError(
                f"Unsupported content type '{upload.content_type}'. Allowed: JPEG, PNG, WebP."
            )

        raw_bytes = await self._read_upload_bounded(upload)
        img_format, ext, width, height, thumb_bytes = self._validate_and_create_thumbnail(raw_bytes)

        self._storage.ensure_directories()

        old_original_rel = image.file_path
        new_original_rel = _original_rel_path(item_id, image_id, ext)
        thumb_rel = _thumbnail_rel_path(item_id, image_id)

        new_original_abs = self._storage.resolve_media_path(new_original_rel)
        thumb_abs = self._storage.resolve_media_path(thumb_rel)

        safe_filename = Path(upload.filename).name if upload.filename else image.original_filename
        demote_existing = bool(is_primary)

        # Snapshot existing bytes before overwriting so DB failures can roll back cleanly
        old_original_abs = self._storage.resolve_media_path(old_original_rel)
        prev_original_bytes = (
            old_original_abs.read_bytes()
            if old_original_rel == new_original_rel and old_original_abs.is_file()
            else None
        )
        prev_thumb_bytes = thumb_abs.read_bytes() if thumb_abs.is_file() else None

        _atomic_write_bytes(new_original_abs, raw_bytes)
        try:
            _atomic_write_bytes(thumb_abs, thumb_bytes)
            image.file_path = new_original_rel
            image.original_filename = safe_filename
            image.image_format = img_format
            image.file_size_bytes = len(raw_bytes)
            image.width = width
            image.height = height
            image.uploaded_at = datetime.now(tz=UTC)
            if image_type is not None:
                image.image_type = image_type
            if is_primary is not None:
                image.is_primary = is_primary

            updated = self._image_repo.update(image, demote_existing_primary=demote_existing)
        except Exception:
            if new_original_rel != old_original_rel:
                new_original_abs.unlink(missing_ok=True)
            elif prev_original_bytes is not None:
                _atomic_write_bytes(new_original_abs, prev_original_bytes)
            if prev_thumb_bytes is not None:
                _atomic_write_bytes(thumb_abs, prev_thumb_bytes)
            raise

        # Remove superseded original if extension changed (e.g. PNG replaced with JPEG)
        if old_original_rel != new_original_rel:
            try:
                old_abs = self._storage.resolve_media_path(old_original_rel)
                old_abs.unlink(missing_ok=True)
            except (PathTraversalError, OSError):
                logger.warning("Failed to remove replaced image file %s", old_original_rel)

        return to_image_response(updated, self._api_v1_prefix)

    def update_image(
        self,
        item_id: str,
        image_id: str,
        payload: ClothingImageUpdate,
    ) -> ClothingImageResponse:
        """Update image metadata (``image_type`` or ``is_primary``)."""
        image = self._get_item_image_or_404(item_id, image_id)
        demote_existing = False

        if payload.image_type is not None:
            image.image_type = payload.image_type
        if payload.is_primary is not None:
            image.is_primary = payload.is_primary
            demote_existing = payload.is_primary

        updated = self._image_repo.update(image, demote_existing_primary=demote_existing)
        return to_image_response(updated, self._api_v1_prefix)

    def list_images(self, item_id: str) -> list[ClothingImageResponse]:
        self._ensure_item_exists(item_id)
        images = self._image_repo.list_for_item(item_id)
        return [to_image_response(img, self._api_v1_prefix) for img in images]

    def remove_image_files(self, images: list[ClothingImage]) -> None:
        """Best-effort removal of original/thumbnail files and empty item folders."""
        for img in images:
            for rel_path in (
                img.file_path,
                _thumbnail_rel_path(img.clothing_item_id, img.id),
            ):
                try:
                    abs_path = self._storage.resolve_media_path(rel_path)
                    abs_path.unlink(missing_ok=True)
                    _prune_empty_dir(abs_path.parent, self._storage.media_dir)
                except (PathTraversalError, OSError):
                    logger.warning("Failed to remove image file %s", rel_path)

    def delete_image(self, item_id: str, image_id: str) -> None:
        image = self._get_item_image_or_404(item_id, image_id)
        self._image_repo.delete_and_promote_next(image)
        self.remove_image_files([image])

    def resolve_media_file(self, image_id: str, variant: str) -> tuple[Path, str]:
        """Resolve a safe local filesystem path and MIME type for serving media."""
        if variant not in ("original", "thumb"):
            raise BadRequestError("Variant must be 'original' or 'thumb'.", code="BAD_REQUEST")

        image = self._image_repo.get_by_id(image_id)
        if image is None:
            raise NotFoundError(f"Image '{image_id}' was not found.", code="IMAGE_NOT_FOUND")

        if variant == "thumb":
            rel_path = _thumbnail_rel_path(image.clothing_item_id, image.id)
            media_type = "image/webp"
        else:
            rel_path = image.file_path
            spec = _FORMAT_SPECS.get(image.image_format.upper())
            media_type = spec[1] if spec else "application/octet-stream"

        abs_path = self._storage.resolve_media_path(rel_path)
        if not abs_path.is_file():
            raise NotFoundError(f"Media file for image '{image_id}' is missing.", code="NOT_FOUND")

        return abs_path, media_type
