"""Service assembling dashboard summary statistics."""

from __future__ import annotations

from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import CategoryItemCount, DashboardSummaryResponse
from app.services.clothing_service import to_clothing_summary


class DashboardService:
    """Builds aggregate summary responses for the dashboard."""

    def __init__(self, repository: DashboardRepository, api_v1_prefix: str = "/api/v1") -> None:
        self._repository = repository
        self._api_v1_prefix = api_v1_prefix

    def get_summary(self, recent_limit: int = 5) -> DashboardSummaryResponse:
        return DashboardSummaryResponse(
            total_items=self._repository.count_items(),
            total_categories=self._repository.count_categories(),
            category_counts=[
                CategoryItemCount(
                    category_id=cat_id,
                    name=name,
                    slug=slug,
                    item_count=count,
                )
                for cat_id, name, slug, count in self._repository.category_item_counts()
            ],
            recently_added=[
                to_clothing_summary(item, self._api_v1_prefix)
                for item in self._repository.recently_added(limit=recent_limit)
            ],
            recently_updated=[
                to_clothing_summary(item, self._api_v1_prefix)
                for item in self._repository.recently_updated(limit=recent_limit)
            ],
            availability_distribution=self._repository.availability_distribution(),
        )
