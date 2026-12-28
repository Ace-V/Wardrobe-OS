"""Focused tests for the AI boundary; model calls are mocked, never networked."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy.orm import Session

from alembic import command
from alembic.config import Config
from app.ai.errors import AIProviderError
from app.ai.ollama_provider import OllamaProvider
from app.ai.schemas import ClothingAnalysis, OutfitSuggestionRequest, OutfitSuggestionResult
from app.core.config import BACKEND_DIR, Settings
from app.database.session import create_db_engine, create_session_factory
from app.jobs.repository import AIJobRepository
from app.workflows.suggest_outfits import OutfitSuggestionError, OutfitSuggestionWorkflow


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


def test_ollama_provider_passes_configurable_think_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured_payloads: list[dict] = []

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "message": {
                    "content": json.dumps(
                        {
                            "name": "Navy Shirt",
                            "category": "tops",
                            "subcategory": "shirts",
                            "brand": "null",
                            "fabric": "unknown",
                            "primary_color": "navy",
                            "style_tags": ["casual", "Casual", "null"],
                            "confidence": {"category": 0.95},
                        }
                    )
                }
            }

    class DummyAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self) -> DummyAsyncClient:
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, _url: str, json: dict) -> DummyResponse:
            captured_payloads.append(json)
            return DummyResponse()

    monkeypatch.setattr(httpx, "AsyncClient", DummyAsyncClient)

    image_path = tmp_path / "item.jpg"
    image_path.write_bytes(b"fake-image-bytes")

    default_provider = OllamaProvider(Settings(env="test", data_dir=tmp_path))
    result = asyncio.run(default_provider.analyze_clothing_image(image_path))
    assert result.category == "tops"
    assert result.brand is None
    assert result.fabric is None
    assert result.style_tags == ["casual"]
    assert "think" not in captured_payloads[0]
    assert captured_payloads[0]["format"] == "json"

    thinking_provider = OllamaProvider(
        Settings(env="test", data_dir=tmp_path, ollama_think=True)
    )
    asyncio.run(thinking_provider.analyze_clothing_image(image_path))
    assert captured_payloads[1]["think"] is True

    non_thinking_provider = OllamaProvider(
        Settings(env="test", data_dir=tmp_path, ollama_think=False)
    )
    asyncio.run(non_thinking_provider.analyze_clothing_image(image_path))
    assert captured_payloads[2]["think"] is False


def test_ollama_provider_reports_read_timeout_clearly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class TimeoutAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self) -> TimeoutAsyncClient:
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, _url: str, json: dict) -> None:
            raise httpx.ReadTimeout("")

    monkeypatch.setattr(httpx, "AsyncClient", TimeoutAsyncClient)

    image_path = tmp_path / "item.jpg"
    image_path.write_bytes(b"fake-image-bytes")

    provider = OllamaProvider(
        Settings(
            env="test",
            data_dir=tmp_path,
            ollama_vision_model="qwen3-vl:4b",
            ai_request_timeout_seconds=45,
        )
    )
    with pytest.raises(AIProviderError) as exc_info:
        asyncio.run(provider.analyze_clothing_image(image_path))

    message = str(exc_info.value)
    assert "ReadTimeout" in message
    assert "qwen3-vl:4b" in message
    assert "45s" in message


def test_outfit_workflow_rejects_items_outside_catalog() -> None:
    class FakeProvider:
        async def suggest_outfits(self, *, catalog, request):
            from app.ai.schemas import OutfitSuggestion

            return [
                OutfitSuggestion(
                    title="Invalid outfit",
                    item_ids=[catalog[0]["id"], "not-in-catalog"],
                    rationale="test",
                    confidence=0.5,
                )
            ]

    with pytest.raises(OutfitSuggestionError, match="not in the catalog") as exc_info:
        asyncio.run(
            OutfitSuggestionWorkflow(FakeProvider()).run(
                catalog=[
                    {"id": "shirt-1", "category": "Tops"},
                    {"id": "jeans-1", "category": "Bottoms"},
                ],
                request=OutfitSuggestionRequest(occasion="date"),
            )
        )
    assert exc_info.value.code == "AI_INVALID_ITEM_ID"


def test_outfit_workflow_limits_suggestions_to_requested_count() -> None:
    class FakeProvider:
        async def suggest_outfits(self, *, catalog, request):
            from app.ai.schemas import OutfitSuggestion

            return [
                OutfitSuggestion(
                    title=f"Outfit {index}",
                    item_ids=["shirt-1", "jeans-1"],
                    rationale="Works together",
                    confidence=0.8,
                )
                for index in range(4)
            ]

    result = asyncio.run(
        OutfitSuggestionWorkflow(FakeProvider()).run(
            catalog=[
                {"id": "shirt-1", "category": "Tops"},
                {"id": "jeans-1", "category": "Bottoms"},
            ],
            request=OutfitSuggestionRequest(count=2),
        )
    )
    assert len(result) == 2


def test_outfit_suggestion_result_validates_complete_result() -> None:
    result = OutfitSuggestionResult(
        request=OutfitSuggestionRequest(occasion="work", count=1),
        suggestions=[
            {
                "title": "Office casual",
                "item_ids": ["shirt-1", "trousers-1"],
                "rationale": "The pieces coordinate well.",
                "confidence": 0.9,
            }
        ],
    )
    assert result.suggestions[0].item_ids == ["shirt-1", "trousers-1"]
