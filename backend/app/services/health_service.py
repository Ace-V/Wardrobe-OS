"""Health check business logic service."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from app.core.config import Settings
from app.repositories.health_repository import HealthRepository
from app.schemas.health import HealthResponse


class HealthService:
    """Evaluates backend and database health."""

    def __init__(self, repository: HealthRepository, settings: Settings) -> None:
        self._repository = repository
        self._settings = settings

    def get_health(self) -> HealthResponse:
        db_ok = self._repository.ping()
        status: Literal["ok", "degraded"] = "ok" if db_ok else "degraded"
        database: Literal["ok", "error"] = "ok" if db_ok else "error"

        return HealthResponse(
            status=status,
            service="wardrobeos-backend",
            version=self._settings.app_version,
            database=database,
            timestamp=datetime.now(tz=UTC),
        )
