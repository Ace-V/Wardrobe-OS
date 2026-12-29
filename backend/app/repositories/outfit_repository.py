"""Persistence operations for saved outfits and feedback."""

from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.saved_outfit import OutfitFeedback, SavedOutfit


class OutfitRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, outfit: SavedOutfit) -> SavedOutfit:
        self._db.add(outfit)
        self._db.commit()
        self._db.refresh(outfit)
        return outfit

    def list(self, *, owner_key: str | None = None) -> list[SavedOutfit]:
        stmt = select(SavedOutfit).where(SavedOutfit.owner_key == owner_key).order_by(
            desc(SavedOutfit.created_at)
        )
        return list(self._db.scalars(stmt))

    def get(self, outfit_id: str, *, owner_key: str | None = None) -> SavedOutfit | None:
        stmt = select(SavedOutfit).where(
            SavedOutfit.id == outfit_id, SavedOutfit.owner_key == owner_key
        )
        return self._db.scalar(stmt)

    def upsert_feedback(
        self,
        *,
        outfit_id: str,
        owner_key: str | None,
        rating: int,
        note: str | None,
        signals: dict[str, bool] | None,
    ) -> OutfitFeedback:
        stmt = select(OutfitFeedback).where(
            OutfitFeedback.outfit_id == outfit_id, OutfitFeedback.owner_key == owner_key
        )
        feedback = self._db.scalar(stmt)
        if feedback is None:
            feedback = OutfitFeedback(outfit_id=outfit_id, owner_key=owner_key)
        feedback.rating = rating
        feedback.note = note
        feedback.signals = signals
        self._db.add(feedback)
        self._db.commit()
        self._db.refresh(feedback)
        return feedback
