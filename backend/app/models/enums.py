"""Domain enumerations shared across ORM models and schemas."""

from __future__ import annotations

from enum import StrEnum


class AvailabilityStatus(StrEnum):
    """Physical availability state of a clothing item."""

    AVAILABLE = "AVAILABLE"
    IN_LAUNDRY = "IN_LAUNDRY"
    STORED_AWAY = "STORED_AWAY"
    DONATED = "DONATED"
    DISCARDED = "DISCARDED"


class ImageType(StrEnum):
    """Viewpoint or purpose of a clothing item photograph."""

    FRONT = "FRONT"
    BACK = "BACK"
    DETAIL = "DETAIL"
    OTHER = "OTHER"
