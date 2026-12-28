"""Clothing-photo analysis workflow and approval/application logic."""

from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path

from fastapi import UploadFile
from starlette.datastructures import Headers

from app.ai.provider import AIProvider
from app.ai.schemas import ClothingAnalysis
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.storage import StorageConfig
from app.models.ai_job import AIJob
from app.repositories.taxonomy_repository import TaxonomyRepository
from app.schemas.clothing import ClothingItemCreate, ClothingItemResponse
from app.services.clothing_service import ClothingService
from app.services.image_service import ImageService


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")


class ClothingAnalysisWorkflow:
    def __init__(
        self,
        *,
        provider: AIProvider,
        storage: StorageConfig,
        taxonomy: TaxonomyRepository,
        clothing: ClothingService,
        images: ImageService,
    ) -> None:
        self._provider = provider
        self._storage = storage
        self._taxonomy = taxonomy
        self._clothing = clothing
        self._images = images

    def build_taxonomy_snapshot(self) -> list[dict]:
        """Return the configured categories and subcategories for AI prompt grounding."""
        return [
            {
                "name": category.name,
                "slug": category.slug,
                "subcategories": [
                    {"name": sub.name, "slug": sub.slug} for sub in category.subcategories
                ],
            }
            for category in self._taxonomy.list_categories()
        ]

    async def analyze(self, source_path: Path) -> ClothingAnalysis:
        taxonomy = self.build_taxonomy_snapshot()
        return await self._provider.analyze_clothing_image(source_path, taxonomy=taxonomy)

    def _find_category(self, name: str, warnings: list[str]):
        wanted = _slug(name)
        categories = self._taxonomy.list_categories()
        if not categories:
            raise BadRequestError(
                "No wardrobe categories are configured.", code="AI_CATEGORY_UNMAPPED"
            )
        for category in categories:
            if category.slug == wanted or _slug(category.name) == wanted:
                return category
        fallback = next((cat for cat in categories if cat.slug == "other"), categories[0])
        warnings.append(
            f"AI category '{name}' did not match a configured category; "
            f"defaulted to '{fallback.name}'."
        )
        return fallback

    def _find_subcategory(self, category, name: str | None, warnings: list[str]):
        if not name:
            return None
        wanted = _slug(name)
        for subcategory in category.subcategories:
            if subcategory.slug == wanted or _slug(subcategory.name) == wanted:
                return subcategory
        warnings.append(
            f"AI subcategory '{name}' did not match a configured subcategory under "
            f"'{category.name}' and was left unassigned."
        )
        return None

    def _find_named(self, values, names: list[str]):
        wanted = {_slug(name) for name in names}
        return [value for value in values if _slug(value.name) in wanted]

    def build_payload(
        self, analysis: ClothingAnalysis, overrides: dict | None = None
    ) -> ClothingItemCreate:
        data = analysis.model_dump()
        if overrides:
            data.update(overrides)

        warnings = [str(w) for w in (data.get("warnings") or []) if str(w).strip()]
        category = self._find_category(str(data["category"]), warnings)
        subcategory = self._find_subcategory(category, data.get("subcategory"), warnings)
        brand_id = None
        if data.get("brand"):
            brand = self._taxonomy.find_brand_by_name_or_slug(
                str(data["brand"]), _slug(str(data["brand"]))
            )
            if brand:
                brand_id = brand.id

        seasons = self._find_named(self._taxonomy.list_seasons(), data.get("season_tags", []))
        occasions = self._find_named(self._taxonomy.list_occasions(), data.get("occasion_tags", []))

        ai_metadata = {
            "analysis_version": 2,
            "formality_level": data.get("formality_level"),
            "warmth_level": data.get("warmth_level"),
            "clothing_role": data.get("clothing_role"),
            "layer_role": data.get("layer_role"),
            "style_tags": data.get("style_tags", []),
            "weather_tags": data.get("weather_tags", []),
            "confidence": data.get("confidence", {}),
            "warnings": warnings,
            "ai_brand_text": data.get("brand"),
        }
        raw_currency = data.get("currency")
        currency = (
            str(raw_currency).strip().upper()
            if isinstance(raw_currency, str) and len(raw_currency.strip()) == 3
            else "INR"
        )
        return ClothingItemCreate(
            name=str(data["name"]),
            description=data.get("description"),
            category_id=category.id,
            subcategory_id=subcategory.id if subcategory else None,
            brand_id=brand_id,
            primary_color=data.get("primary_color"),
            secondary_color=data.get("secondary_color"),
            pattern=data.get("pattern"),
            fabric=data.get("fabric"),
            fit=data.get("fit"),
            gender=data.get("gender"),
            currency=currency,
            ai_metadata=ai_metadata,
            season_ids=[season.id for season in seasons],
            occasion_ids=[occasion.id for occasion in occasions],
        )

    async def apply(
        self,
        *,
        job: AIJob,
        analysis: ClothingAnalysis,
        overrides: dict | None = None,
    ) -> ClothingItemResponse:
        payload = self.build_payload(analysis, overrides)
        source_path = self._storage.tmp_dir / str(job.input_data["source_filename"])
        if not source_path.is_file():
            raise NotFoundError(
                "The original analysis photo is no longer available.", code="AI_SOURCE_MISSING"
            )

        item = self._clothing.create_item(payload)
        raw = source_path.read_bytes()
        upload = UploadFile(
            file=BytesIO(raw),
            filename=str(job.input_data.get("original_filename") or "wardrobe-photo.jpg"),
            headers=Headers(
                {"content-type": str(job.input_data.get("content_type") or "image/jpeg")}
            ),
        )
        try:
            await self._images.upload_image(item.id, upload, is_primary=True)
        except Exception:
            # Keep the source photo for a later retry, but do not leave a half-created item.
            self._clothing.delete_item(item.id)
            raise
        source_path.unlink(missing_ok=True)
        return self._clothing.get_item(item.id)
