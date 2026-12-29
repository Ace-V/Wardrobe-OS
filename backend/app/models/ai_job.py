"""Durable background jobs used by the local AI workflows."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class AIJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A restart-safe unit of AI work stored in SQLite."""

    __tablename__ = "ai_jobs"
    __table_args__ = (
        Index("ix_ai_jobs_status_available_at", "status", "available_at"),
        Index("ix_ai_jobs_created_at", "created_at"),
        Index("ix_ai_jobs_owner_created", "owner_key", "created_at"),
    )

    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    input_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    result_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
