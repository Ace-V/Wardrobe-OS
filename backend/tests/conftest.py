"""Shared pytest fixtures for WardrobeOS backend tests."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    """Create isolated settings backed by a temporary directory and SQLite DB."""
    data_dir = tmp_path / "data"
    return Settings(
        env="test",
        data_dir=data_dir,
        database_url=f"sqlite:///{(data_dir / 'test_wardrobe.db').as_posix()}",
        log_level="WARNING",
        log_format="console",
    )


@pytest.fixture()
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    """Yield a FastAPI TestClient wired to isolated test storage and database."""
    app = create_app(settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client
