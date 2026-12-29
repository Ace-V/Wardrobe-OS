"""Persisted outfit suggestions and user feedback."""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Float, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class SavedOutfit(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A user-approved snapshot of an outfit suggestion.

    The nullable owner_key is a Phase 1 local-profile boundary. Phase 2 will replace
    it with a required user_id foreign key without changing the outfit contract.
    """

    __tablename__ = "saved_outfits"
    __table_args__ = (
        Index("ix_saved_outfits_owner_created", "owner_key", "created_at"),
    )

    owner_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    item_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    occasion_fit: Mapped[str | None] = mapped_column(String(200), nullable=True)
    weather_fit: Mapped[str | None] = mapped_column(String(200), nullable=True)
    occasion: Mapped[str | None] = mapped_column(String(100), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="ai")


class OutfitFeedback(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Explicit feedback used to improve ranking in later phases."""

    __tablename__ = "outfit_feedback"
    __table_args__ = (
        UniqueConstraint("outfit_id", "owner_key", name="uq_outfit_feedback_outfit_owner"),
        Index("ix_outfit_feedback_owner_created", "owner_key", "created_at"),
    )

    outfit_id: Mapped[str] = mapped_column(String(36), nullable=False)
    owner_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    signals: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
