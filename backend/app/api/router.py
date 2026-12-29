"""Top-level API router aggregator."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    ai,
    auth,
    brands,
    categories,
    clothing,
    dashboard,
    health,
    images,
    media,
    outfits,
    taxonomy,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(clothing.router)
api_v1_router.include_router(categories.router)
api_v1_router.include_router(brands.router)
api_v1_router.include_router(taxonomy.router)
api_v1_router.include_router(images.router)
api_v1_router.include_router(media.router)
api_v1_router.include_router(dashboard.router)
api_v1_router.include_router(ai.router)
api_v1_router.include_router(outfits.router)
