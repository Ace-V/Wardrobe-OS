"""Repository for ClothingImage metadata persistence."""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import ClothingImage


class ImageRepository:
    """Data access layer for clothing image metadata rows."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, image_id: str) -> ClothingImage | None:
        return self._db.get(ClothingImage, image_id)

    def get_for_item(self, item_id: str, image_id: str) -> ClothingImage | None:
        stmt = select(ClothingImage).where(
            ClothingImage.id == image_id,
            ClothingImage.clothing_item_id == item_id,
        )
        return self._db.scalar(stmt)

    def list_for_item(self, item_id: str) -> list[ClothingImage]:
        stmt = (
            select(ClothingImage)
            .where(ClothingImage.clothing_item_id == item_id)
            .order_by(ClothingImage.is_primary.desc(), ClothingImage.uploaded_at.asc())
        )
        return list(self._db.scalars(stmt).all())

    def has_images(self, item_id: str) -> bool:
        stmt = select(ClothingImage.id).where(ClothingImage.clothing_item_id == item_id).limit(1)
        return self._db.scalar(stmt) is not None

    def clear_primary_flag(self, item_id: str) -> None:
        self._db.execute(
            update(ClothingImage)
            .where(ClothingImage.clothing_item_id == item_id, ClothingImage.is_primary.is_(True))
            .values(is_primary=False)
        )

    def create(
        self, image: ClothingImage, *, demote_existing_primary: bool = False
    ) -> ClothingImage:
        if demote_existing_primary:
            self.clear_primary_flag(image.clothing_item_id)
        self._db.add(image)
        self._db.commit()
        self._db.refresh(image)
        return image

    def update(
        self, image: ClothingImage, *, demote_existing_primary: bool = False
    ) -> ClothingImage:
        if demote_existing_primary:
            self._db.execute(
                update(ClothingImage)
                .where(
                    ClothingImage.clothing_item_id == image.clothing_item_id,
                    ClothingImage.id != image.id,
                    ClothingImage.is_primary.is_(True),
                )
                .values(is_primary=False)
            )
        self._db.add(image)
        self._db.commit()
        self._db.refresh(image)
        return image

    def delete_and_promote_next(self, image: ClothingImage) -> None:
        """Delete an image row and promote the oldest remaining photo if it was primary."""
        item_id = image.clothing_item_id
        was_primary = image.is_primary

        self._db.delete(image)
        self._db.flush()

        if was_primary:
            next_image = self._db.scalar(
                select(ClothingImage)
                .where(ClothingImage.clothing_item_id == item_id)
                .order_by(ClothingImage.uploaded_at.asc())
                .limit(1)
            )
            if next_image is not None:
                next_image.is_primary = True
                self._db.add(next_image)

        self._db.commit()
