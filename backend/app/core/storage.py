"""Centralized local storage directory layout and management."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings
from app.utils.paths import resolve_safe_path


@dataclass(frozen=True)
class StorageConfig:
    """Resolved local filesystem paths for WardrobeOS runtime data.

    Original images are stored strictly on the local filesystem outside SQLite.
    """

    data_dir: Path
    media_dir: Path
    originals_dir: Path
    derived_dir: Path
    thumbs_dir: Path
    medium_dir: Path
    tmp_dir: Path
    backups_dir: Path
    logs_dir: Path
    max_upload_bytes: int
    thumb_max_size: int
    medium_max_size: int

    @classmethod
    def from_settings(cls, settings: Settings) -> StorageConfig:
        return cls(
            data_dir=settings.resolved_data_dir,
            media_dir=settings.resolved_media_dir,
            originals_dir=settings.originals_dir,
            derived_dir=settings.derived_dir,
            thumbs_dir=settings.thumbs_dir,
            medium_dir=settings.medium_dir,
            tmp_dir=settings.tmp_dir,
            backups_dir=settings.backups_dir,
            logs_dir=settings.logs_dir,
            max_upload_bytes=settings.max_upload_bytes,
            thumb_max_size=settings.thumb_max_size,
            medium_max_size=settings.medium_max_size,
        )

    def item_original_dir(self, item_id: str) -> Path:
        """Return ``clothing_images/<item_id>/original`` safely inside ``media_dir``."""
        return self.resolve_media_path(f"{item_id}/original")

    def item_thumbnails_dir(self, item_id: str) -> Path:
        """Return ``clothing_images/<item_id>/thumbnails`` safely inside ``media_dir``."""
        return self.resolve_media_path(f"{item_id}/thumbnails")

    def ensure_directories(self) -> None:
        """Create required local storage directories if they do not yet exist."""
        for directory in (
            self.data_dir,
            self.media_dir,
            self.tmp_dir,
            self.backups_dir,
            self.logs_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    def resolve_media_path(self, relative_path: str | Path) -> Path:
        """Safely resolve a relative media key within ``media_dir``."""
        return resolve_safe_path(self.media_dir, relative_path)
