"""Business logic for hierarchical categories and reusable brands."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ConflictError, NotFoundError
from app.models import Brand, Category
from app.repositories.taxonomy_repository import TaxonomyRepository
from app.schemas.taxonomy import (
    BrandCreate,
    BrandResponse,
    BrandUpdate,
    CategoryResponse,
    OccasionResponse,
    SeasonResponse,
    SubcategoryResponse,
)
from app.utils.text import slugify


class TaxonomyService:
    """Service managing categories and brands."""

    def __init__(self, repository: TaxonomyRepository) -> None:
        self._repository = repository

    # --- Categories ---

    def _build_category_tree(self, categories: list[Category]) -> list[CategoryResponse]:
        nodes: dict[str, CategoryResponse] = {}
        for cat in categories:
            nodes[cat.id] = CategoryResponse(
                id=cat.id,
                name=cat.name,
                slug=cat.slug,
                description=cat.description,
                parent_id=cat.parent_id,
                sort_order=cat.sort_order,
                is_system=cat.is_system,
                subcategories=[SubcategoryResponse.model_validate(s) for s in cat.subcategories],
                children=[],
            )

        roots: list[CategoryResponse] = []
        for cat in categories:
            node = nodes[cat.id]
            if cat.parent_id and cat.parent_id in nodes:
                nodes[cat.parent_id].children.append(node)
            else:
                roots.append(node)
        return roots

    def list_categories(self) -> list[CategoryResponse]:
        categories = self._repository.list_categories()
        return self._build_category_tree(categories)

    def get_category(self, category_id: str) -> CategoryResponse:
        categories = self._repository.list_categories()
        target = next((c for c in categories if c.id == category_id), None)
        if target is None:
            raise NotFoundError(
                f"Category '{category_id}' was not found.", code="CATEGORY_NOT_FOUND"
            )

        nodes: dict[str, CategoryResponse] = {}
        for cat in categories:
            nodes[cat.id] = CategoryResponse(
                id=cat.id,
                name=cat.name,
                slug=cat.slug,
                description=cat.description,
                parent_id=cat.parent_id,
                sort_order=cat.sort_order,
                is_system=cat.is_system,
                subcategories=[SubcategoryResponse.model_validate(s) for s in cat.subcategories],
                children=[],
            )
        for cat in categories:
            if cat.parent_id and cat.parent_id in nodes:
                nodes[cat.parent_id].children.append(nodes[cat.id])
        return nodes[target.id]

    # --- Brands ---

    def list_brands(self, query: str | None = None) -> list[BrandResponse]:
        return [BrandResponse.model_validate(b) for b in self._repository.list_brands(query)]

    def create_brand(self, payload: BrandCreate) -> BrandResponse:
        name = payload.name.strip()
        slug = slugify(name)
        if self._repository.find_brand_by_name_or_slug(name, slug) is not None:
            raise ConflictError(f"Brand '{name}' already exists.", code="DUPLICATE_BRAND")

        brand = Brand(
            name=name,
            slug=slug,
            website=payload.website,
            notes=payload.notes,
        )
        try:
            created = self._repository.create_brand(brand)
        except IntegrityError as exc:
            raise ConflictError(f"Brand '{name}' already exists.", code="DUPLICATE_BRAND") from exc
        return BrandResponse.model_validate(created)

    def update_brand(self, brand_id: str, payload: BrandUpdate) -> BrandResponse:
        brand = self._repository.get_brand(brand_id)
        if brand is None:
            raise NotFoundError(f"Brand '{brand_id}' was not found.", code="BRAND_NOT_FOUND")

        name = payload.name.strip()
        slug = slugify(name)
        if self._repository.find_brand_by_name_or_slug(name, slug, exclude_id=brand_id) is not None:
            raise ConflictError(f"Brand '{name}' already exists.", code="DUPLICATE_BRAND")

        brand.name = name
        brand.slug = slug
        brand.website = payload.website
        brand.notes = payload.notes
        updated = self._repository.update_brand(brand)
        return BrandResponse.model_validate(updated)

    def delete_brand(self, brand_id: str) -> None:
        brand = self._repository.get_brand(brand_id)
        if brand is None:
            raise NotFoundError(f"Brand '{brand_id}' was not found.", code="BRAND_NOT_FOUND")
        self._repository.delete_brand(brand)

    # --- Seasons & Occasions ---

    def list_seasons(self) -> list[SeasonResponse]:
        return [SeasonResponse.model_validate(s) for s in self._repository.list_seasons()]

    def list_occasions(self) -> list[OccasionResponse]:
        return [OccasionResponse.model_validate(o) for o in self._repository.list_occasions()]
