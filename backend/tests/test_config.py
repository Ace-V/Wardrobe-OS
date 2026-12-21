"""Tests for centralized configuration, storage layout, and safe paths."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.storage import StorageConfig
from app.utils.paths import PathTraversalError, resolve_safe_path


def test_default_sqlite_and_media_paths_derive_from_data_dir(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "wardrobe_data", database_url=None, media_dir=None)
    assert settings.effective_database_url.startswith("sqlite:///")
    assert settings.default_sqlite_path == (tmp_path / "wardrobe_data" / "wardrobe.db").resolve()
    assert settings.resolved_media_dir == (tmp_path / "wardrobe_data" / "clothing_images").resolve()


def test_cors_origins_parses_comma_separated_string() -> None:
    settings = Settings(cors_origins="http://localhost:8081, http://192.168.1.10:8081")
    assert settings.cors_origins == ["http://localhost:8081", "http://192.168.1.10:8081"]


def test_storage_config_creates_required_directories(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data")
    storage = StorageConfig.from_settings(settings)
    storage.ensure_directories()

    assert storage.media_dir.is_dir()
    assert storage.tmp_dir.is_dir()
    assert storage.backups_dir.is_dir()
    assert storage.logs_dir.is_dir()


def test_resolve_safe_path_blocks_traversal(tmp_path: Path) -> None:
    base = tmp_path / "media"
    base.mkdir()

    safe = resolve_safe_path(base, "originals/2026/12/item.jpg")
    assert safe.is_relative_to(base.resolve())

    with pytest.raises(PathTraversalError):
        resolve_safe_path(base, "../secret.txt")

    with pytest.raises(PathTraversalError):
        resolve_safe_path(base, base / "absolute.jpg")
