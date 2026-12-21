"""Dashboard summary endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_dashboard_service
from app.schemas.dashboard import DashboardSummaryResponse
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    summary="Get wardrobe dashboard summary metrics",
)
def get_dashboard_summary(
    service: Annotated[DashboardService, Depends(get_dashboard_service)],
    recent_limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> DashboardSummaryResponse:
    return service.get_summary(recent_limit=recent_limit)
