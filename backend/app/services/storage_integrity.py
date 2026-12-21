"""Storage integrity checker comparing SQLite image records against local disk."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import StorageConfig
from app.database.session import create_db_engine, create_session_factory
from app.models import ClothingImage
from app.services.image_service import _thumbnail_rel_path
from app.utils.paths import PathTraversalError


@dataclass(frozen=True)
class StorageIntegrityReport:
    """Summary of discrepancies between SQLite ``clothing_images`` and disk files."""

    total_db_images: int
    total_disk_files: int
    missing_originals: list[str]
    missing_thumbnails: list[str]
    orphaned_files: list[str]
    stale_tmp_files: list[str]
    invalid_paths: list[str]

    @property
    def is_healthy(self) -> bool:
        return (
            not self.missing_originals
            and not self.missing_thumbnails
            and not self.orphaned_files
            and not self.stale_tmp_files
            and not self.invalid_paths
        )


def check_storage_integrity(session: Session, storage: StorageConfig) -> StorageIntegrityReport:
    """Inspect DB image rows and local filesystem without modifying any files."""
    storage.ensure_directories()

    images = list(session.scalars(select(ClothingImage)).all())
    expected_files: set[Path] = set()
    missing_originals: list[str] = []
    missing_thumbnails: list[str] = []
    invalid_paths: list[str] = []

    for img in images:
        try:
            orig_abs = storage.resolve_media_path(img.file_path)
            expected_files.add(orig_abs)
            if not orig_abs.is_file():
                missing_originals.append(img.file_path)
        except PathTraversalError:
            invalid_paths.append(img.file_path)

        thumb_rel = _thumbnail_rel_path(img.clothing_item_id, img.id)
        try:
            thumb_abs = storage.resolve_media_path(thumb_rel)
            expected_files.add(thumb_abs)
            if not thumb_abs.is_file():
                missing_thumbnails.append(thumb_rel)
        except PathTraversalError:
            invalid_paths.append(thumb_rel)

    disk_files = [p.resolve() for p in storage.media_dir.rglob("*") if p.is_file()]
    orphaned_files = sorted(
        p.relative_to(storage.media_dir.resolve()).as_posix()
        for p in disk_files
        if p not in expected_files
    )

    stale_tmp_files = sorted(
        p.relative_to(storage.tmp_dir.resolve()).as_posix()
        for p in storage.tmp_dir.rglob("*")
        if p.is_file()
    )

    return StorageIntegrityReport(
        total_db_images=len(images),
        total_disk_files=len(disk_files),
        missing_originals=sorted(missing_originals),
        missing_thumbnails=sorted(missing_thumbnails),
        orphaned_files=orphaned_files,
        stale_tmp_files=stale_tmp_files,
        invalid_paths=sorted(invalid_paths),
    )


def main() -> None:
    """CLI entrypoint: ``poetry run python -m app.services.storage_integrity``."""
    settings = get_settings()
    storage = StorageConfig.from_settings(settings)
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as session:
            report = check_storage_integrity(session, storage)
        payload = asdict(report)
        payload["is_healthy"] = report.is_healthy
        print(json.dumps(payload, indent=2))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
