"""Health check response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response payload for ``GET /api/v1/health``."""

    status: Literal["ok", "degraded"] = Field(description="Overall backend health status.")
    service: str = Field(description="Service identifier.")
    version: str = Field(description="Application version.")
    database: Literal["ok", "error"] = Field(description="Database connectivity status.")
    timestamp: datetime = Field(description="UTC timestamp of the health check.")
