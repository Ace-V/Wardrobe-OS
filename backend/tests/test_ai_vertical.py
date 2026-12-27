"""Focused tests for the AI boundary; model calls are mocked, never networked."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy.orm import Session

from alembic import command
from app.ai.schemas import ClothingAnalysis
from app.core.config import BACKEND_DIR, Settings
from app.database.session import create_db_engine, create_session_factory
from app.jobs.repository import AIJobRepository


@pytest.fixture()
def db_session(tmp_path: Path) -> Session:
    db_path = tmp_path / "ai_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")
    engine = create_db_engine(Settings(env="test", data_dir=tmp_path, database_url=db_url))
    session = create_session_factory(engine)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_clothing_analysis_schema_requires_safe_ranges() -> None:
    result = ClothingAnalysis(
        name="Navy shirt",
        category="tops",
        formality_level=3,
        warmth_level=1,
        confidence={"category": 0.98},
    )
    assert result.category == "tops"
    assert result.confidence["category"] == 0.98


def test_clothing_analysis_schema_rejects_invalid_formality() -> None:
    try:
        ClothingAnalysis(name="Shirt", category="tops", formality_level=8)
    except ValueError:
        return
    raise AssertionError("formality_level outside 1..5 should be rejected")


def test_job_repository_claim_and_retry(db_session) -> None:
    repository = AIJobRepository(db_session)
    job = repository.create(
        job_type="clothing_analysis",
        input_data={"source_filename": "photo.bin"},
        max_attempts=2,
    )

    claimed = repository.claim_next()
    assert claimed is not None
    assert claimed.id == job.id
    assert claimed.status == "running"
    assert claimed.attempts == 1

    retried = repository.fail_or_retry(claimed, "Ollama unavailable")
    assert retried.status == "queued"
    assert retried.error_message == "Ollama unavailable"
    available_at = retried.available_at
    if available_at.tzinfo is None:
        available_at = available_at.replace(tzinfo=UTC)
    assert available_at >= datetime.now(tz=UTC) - timedelta(seconds=1)
