"""Business logic for clothing item CRUD, search, filtering, and pagination."""

from __future__ import annotations

import math

from app.core.exceptions import BadRequestError, NotFoundError
from app.models import AvailabilityStatus, ClothingItem, Occasion, Season
from app.repositories.clothing_repository import ClothingRepository
from app.repositories.taxonomy_repository import TaxonomyRepository
from app.schemas.clothing import (
    ClothingItemCreate,
    ClothingItemPatch,
    ClothingItemResponse,
    ClothingItemSummary,
    ClothingItemUpdate,
)
from app.schemas.common import PaginatedResponse
from app.schemas.taxonomy import (
    BrandBrief,
    CategoryBrief,
    OccasionResponse,
    SeasonResponse,
    SubcategoryBrief,
)
from app.services.image_service import ImageService, to_image_response


def to_clothing_summary(item: ClothingItem, api_v1_prefix: str = "/api/v1") -> ClothingItemSummary:
    primary_img = next((img for img in item.images if img.is_primary), None)
    if primary_img is None and item.images:
        primary_img = item.images[0]

    return ClothingItemSummary(
        id=item.id,
        name=item.name,
        category=CategoryBrief.model_validate(item.category),
        subcategory=SubcategoryBrief.model_validate(item.subcategory) if item.subcategory else None,
        brand=BrandBrief.model_validate(item.brand) if item.brand else None,
        primary_color=item.primary_color,
        secondary_color=item.secondary_color,
        availability_status=item.availability_status,
        purchase_date=item.purchase_date,
        purchase_price=item.purchase_price,
        currency=item.currency,
        primary_image=to_image_response(primary_img, api_v1_prefix) if primary_img else None,
        seasons=[SeasonResponse.model_validate(s) for s in item.seasons],
        occasions=[OccasionResponse.model_validate(o) for o in item.occasions],
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def to_clothing_response(
    item: ClothingItem, api_v1_prefix: str = "/api/v1"
) -> ClothingItemResponse:
    return ClothingItemResponse(
        id=item.id,
        name=item.name,
        description=item.description,
        category=CategoryBrief.model_validate(item.category),
        subcategory=SubcategoryBrief.model_validate(item.subcategory) if item.subcategory else None,
        brand=BrandBrief.model_validate(item.brand) if item.brand else None,
        primary_color=item.primary_color,
        secondary_color=item.secondary_color,
        pattern=item.pattern,
        fabric=item.fabric,
        fit=item.fit,
        gender=item.gender,
        purchase_date=item.purchase_date,
        purchase_price=item.purchase_price,
        currency=item.currency,
        availability_status=item.availability_status,
        ai_metadata=item.ai_metadata,
        images=[to_image_response(img, api_v1_prefix) for img in item.images],
        seasons=[SeasonResponse.model_validate(s) for s in item.seasons],
        occasions=[OccasionResponse.model_validate(o) for o in item.occasions],
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


class ClothingService:
    """Service coordinating clothing item operations and validation."""

    def __init__(
        self,
        clothing_repo: ClothingRepository,
        taxonomy_repo: TaxonomyRepository,
        image_service: ImageService,
        api_v1_prefix: str = "/api/v1",
    ) -> None:
        self._clothing_repo = clothing_repo
        self._taxonomy_repo = taxonomy_repo
        self._image_service = image_service
        self._api_v1_prefix = api_v1_prefix

    def _validate_references(
        self,
        *,
        category_id: str,
        subcategory_id: str | None,
        brand_id: str | None,
        season_ids: list[str] | None = None,
        occasion_ids: list[str] | None = None,
    ) -> tuple[list[Season] | None, list[Occasion] | None]:
        category = self._taxonomy_repo.get_category(category_id)
        if category is None:
            raise NotFoundError(
                f"Category '{category_id}' was not found.", code="CATEGORY_NOT_FOUND"
            )

        if subcategory_id is not None:
            subcategory = self._taxonomy_repo.get_subcategory(subcategory_id)
            if subcategory is None:
                raise NotFoundError(
                    f"Subcategory '{subcategory_id}' was not found.", code="SUBCATEGORY_NOT_FOUND"
                )
            if subcategory.category_id != category_id:
                raise BadRequestError(
                    f"Subcategory '{subcategory_id}' does not belong to category '{category_id}'.",
                    code="INVALID_SUBCATEGORY",
                )

        if brand_id is not None and self._taxonomy_repo.get_brand(brand_id) is None:
            raise NotFoundError(f"Brand '{brand_id}' was not found.", code="BRAND_NOT_FOUND")

        seasons: list[Season] | None = None
        if season_ids is not None:
            unique_ids = list(dict.fromkeys(season_ids))
            seasons = self._taxonomy_repo.list_seasons_by_ids(unique_ids)
            if len(seasons) != len(unique_ids):
                found = {s.id for s in seasons}
                missing = [sid for sid in unique_ids if sid not in found]
                raise NotFoundError(f"Season(s) not found: {missing}", code="SEASON_NOT_FOUND")

        occasions: list[Occasion] | None = None
        if occasion_ids is not None:
            unique_ids = list(dict.fromkeys(occasion_ids))
            occasions = self._taxonomy_repo.list_occasions_by_ids(unique_ids)
            if len(occasions) != len(unique_ids):
                found = {o.id for o in occasions}
                missing = [oid for oid in unique_ids if oid not in found]
                raise NotFoundError(f"Occasion(s) not found: {missing}", code="OCCASION_NOT_FOUND")

        return seasons, occasions

    def create_item(self, payload: ClothingItemCreate) -> ClothingItemResponse:
        seasons, occasions = self._validate_references(
            category_id=payload.category_id,
            subcategory_id=payload.subcategory_id,
            brand_id=payload.brand_id,
            season_ids=payload.season_ids,
            occasion_ids=payload.occasion_ids,
        )
        item = ClothingItem(
            name=payload.name,
            description=payload.description,
            category_id=payload.category_id,
            subcategory_id=payload.subcategory_id,
            brand_id=payload.brand_id,
            primary_color=payload.primary_color,
            secondary_color=payload.secondary_color,
            pattern=payload.pattern,
            fabric=payload.fabric,
            fit=payload.fit,
            gender=payload.gender,
            purchase_date=payload.purchase_date,
            purchase_price=payload.purchase_price,
            currency=payload.currency,
            availability_status=payload.availability_status,
            ai_metadata=payload.ai_metadata,
            seasons=seasons or [],
            occasions=occasions or [],
        )
        created = self._clothing_repo.create(item)
        return to_clothing_response(created, self._api_v1_prefix)

    def get_item(self, item_id: str) -> ClothingItemResponse:
        item = self._clothing_repo.get_by_id(item_id)
        if item is None:
            raise NotFoundError(f"Clothing item '{item_id}' was not found.", code="ITEM_NOT_FOUND")
        return to_clothing_response(item, self._api_v1_prefix)

    def list_items(
        self,
        *,
        q: str | None = None,
        category_id: str | None = None,
        subcategory_id: str | None = None,
        brand_id: str | None = None,
        color: str | None = None,
        season_id: str | None = None,
        occasion_id: str | None = None,
        availability_status: AvailabilityStatus | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[ClothingItemSummary]:
        items, total = self._clothing_repo.list_items(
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
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return PaginatedResponse(
            items=[to_clothing_summary(item, self._api_v1_prefix) for item in items],
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
            has_next=page < total_pages,
        )

    def update_item(self, item_id: str, payload: ClothingItemUpdate) -> ClothingItemResponse:
        item = self._clothing_repo.get_by_id(item_id)
        if item is None:
            raise NotFoundError(f"Clothing item '{item_id}' was not found.", code="ITEM_NOT_FOUND")

        seasons, occasions = self._validate_references(
            category_id=payload.category_id,
            subcategory_id=payload.subcategory_id,
            brand_id=payload.brand_id,
            season_ids=payload.season_ids,
            occasion_ids=payload.occasion_ids,
        )

        item.name = payload.name
        item.description = payload.description
        item.category_id = payload.category_id
        item.subcategory_id = payload.subcategory_id
        item.brand_id = payload.brand_id
        item.primary_color = payload.primary_color
        item.secondary_color = payload.secondary_color
        item.pattern = payload.pattern
        item.fabric = payload.fabric
        item.fit = payload.fit
        item.gender = payload.gender
        item.purchase_date = payload.purchase_date
        item.purchase_price = payload.purchase_price
        item.currency = payload.currency
        item.availability_status = payload.availability_status
        item.ai_metadata = payload.ai_metadata
        item.seasons = seasons or []
        item.occasions = occasions or []

        updated = self._clothing_repo.update(item)
        return to_clothing_response(updated, self._api_v1_prefix)

    def patch_item(self, item_id: str, payload: ClothingItemPatch) -> ClothingItemResponse:
        item = self._clothing_repo.get_by_id(item_id)
        if item is None:
            raise NotFoundError(f"Clothing item '{item_id}' was not found.", code="ITEM_NOT_FOUND")

        fields_set = payload.model_fields_set
        target_category_id = (
            payload.category_id
            if "category_id" in fields_set and payload.category_id is not None
            else item.category_id
        )
        target_subcategory_id = (
            payload.subcategory_id if "subcategory_id" in fields_set else item.subcategory_id
        )
        target_brand_id = payload.brand_id if "brand_id" in fields_set else item.brand_id
        target_season_ids = payload.season_ids if "season_ids" in fields_set else None
        target_occasion_ids = payload.occasion_ids if "occasion_ids" in fields_set else None

        seasons, occasions = self._validate_references(
            category_id=target_category_id,
            subcategory_id=target_subcategory_id,
            brand_id=target_brand_id,
            season_ids=target_season_ids,
            occasion_ids=target_occasion_ids,
        )

        scalar_fields = (
            "name",
            "description",
            "category_id",
            "subcategory_id",
            "brand_id",
            "primary_color",
            "secondary_color",
            "pattern",
            "fabric",
            "fit",
            "gender",
            "purchase_date",
            "purchase_price",
            "currency",
            "availability_status",
            "ai_metadata",
        )
        for field_name in scalar_fields:
            if field_name in fields_set:
                value = getattr(payload, field_name)
                if value is None and field_name in (
                    "name",
                    "category_id",
                    "currency",
                    "availability_status",
                ):
                    raise BadRequestError(f"Field '{field_name}' cannot be null.")
                setattr(item, field_name, value)

        if "season_ids" in fields_set:
            item.seasons = seasons or []
        if "occasion_ids" in fields_set:
            item.occasions = occasions or []

        updated = self._clothing_repo.update(item)
        return to_clothing_response(updated, self._api_v1_prefix)

    def delete_item(self, item_id: str) -> None:
        item = self._clothing_repo.get_by_id(item_id)
        if item is None:
            raise NotFoundError(f"Clothing item '{item_id}' was not found.", code="ITEM_NOT_FOUND")
        images_to_remove = list(item.images)
        self._clothing_repo.delete(item)
        self._image_service.remove_image_files(images_to_remove)
