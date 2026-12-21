"""Association tables for many-to-many clothing item relationships."""

from __future__ import annotations

from sqlalchemy import Column, ForeignKey, String, Table

from app.database.base import Base

clothing_item_seasons = Table(
    "clothing_item_seasons",
    Base.metadata,
    Column(
        "clothing_item_id",
        String(36),
        ForeignKey("clothing_items.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "season_id",
        String(36),
        ForeignKey("seasons.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

clothing_item_occasions = Table(
    "clothing_item_occasions",
    Base.metadata,
    Column(
        "clothing_item_id",
        String(36),
        ForeignKey("clothing_items.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "occasion_id",
        String(36),
        ForeignKey("occasions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)
