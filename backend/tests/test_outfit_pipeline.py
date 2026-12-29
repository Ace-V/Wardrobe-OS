"""Regression tests for Milestone 1 outfit pipeline and AI apply workflow."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.errors import AIProviderError
from app.ai.ollama_provider import OllamaProvider
from app.ai.schemas import (
    ClothingAnalysis,
    OutfitSuggestion,
    OutfitSuggestionRequest,
)
from app.core.config import Settings
from app.database.seed import seed_database
from app.database.session import create_db_engine, create_session_factory
from app.jobs.repository import AIJobRepository
from app.main import create_app
from app.models import AvailabilityStatus, Category, ClothingItem
from app.repositories.clothing_repository import ClothingRepository
from app.repositories.taxonomy_repository import TaxonomyRepository
from app.services.clothing_service import ClothingService
from app.services.image_service import ImageService
from app.workflows.analyze_clothing import ClothingAnalysisWorkflow
from app.workflows.suggest_outfits import (
    OutfitSuggestionError,
    OutfitSuggestionWorkflow,
    build_wardrobe_catalog,
)


def _make_app(tmp_path: Path) -> tuple[TestClient, object]:
    db_path = tmp_path / "pipeline_test.db"
    settings = Settings(
        env="test",
        ai_enabled=True,
        ai_provider="ollama",
        data_dir=tmp_path,
        database_url=f"sqlite:///{db_path.as_posix()}",
    )
    app = create_app(settings)
    from app.database.base import Base

    Base.metadata.create_all(app.state.engine)
    client = TestClient(app)
    with app.state.session_factory() as db:
        seed_database(db)
    return client, app.state.session_factory


def _seed_items(
    session_factory,
    count: int,
    *,
    status: AvailabilityStatus = AvailabilityStatus.AVAILABLE,
    category_slug: str = "tops",
    name_prefix: str = "Item",
) -> list[str]:
    ids: list[str] = []
    with session_factory() as db:
        cat = db.query(Category).filter(Category.slug == category_slug).first()
        assert cat is not None
        for idx in range(count):
            item = ClothingItem(
                name=f"{name_prefix} {idx + 1}",
                category_id=cat.id,
                availability_status=status,
                currency="INR",
            )
            db.add(item)
            db.flush()
            ids.append(item.id)
        db.commit()
    return ids


def test_saved_outfit_can_be_created_and_rated(tmp_path: Path) -> None:
    client, _ = _make_app(tmp_path)
    payload = {
        "title": "Wedding look",
        "item_ids": ["item-top", "item-bottom"],
        "rationale": "The colors and formality work together.",
        "occasion_fit": "Appropriate for a wedding.",
        "weather_fit": None,
        "occasion": "wedding",
        "confidence": 0.88,
    }
    saved = client.post("/api/v1/outfits", json=payload)
    assert saved.status_code == 201
    outfit = saved.json()
    assert outfit["title"] == "Wedding look"

    listed = client.get("/api/v1/outfits")
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == outfit["id"]

    feedback = client.post(
        f"/api/v1/outfits/{outfit['id']}/feedback",
        json={"rating": 5, "signals": {"liked": True}},
    )
    assert feedback.status_code == 201
    assert feedback.json()["rating"] == 5


# --- Task 1: Pagination & catalog eligibility ---


def test_outfit_suggestions_zero_and_one_item_return_conflict(tmp_path: Path) -> None:
    client, session_factory = _make_app(tmp_path)

    resp0 = client.post("/api/v1/ai/outfit-suggestions", json={"occasion": "casual", "count": 3})
    assert resp0.status_code == 409
    assert resp0.json()["error"]["code"] == "AI_WARDROBE_TOO_SMALL"

    _seed_items(session_factory, 1, category_slug="tops")
    resp1 = client.post("/api/v1/ai/outfit-suggestions", json={"occasion": "casual", "count": 3})
    assert resp1.status_code == 409
    assert resp1.json()["error"]["code"] == "AI_WARDROBE_TOO_SMALL"


def test_outfit_suggestions_16_items_and_excludes_unavailable(tmp_path: Path) -> None:
    client, session_factory = _make_app(tmp_path)
    avail_ids = _seed_items(session_factory, 16, status=AvailabilityStatus.AVAILABLE)
    excluded_ids = (
        _seed_items(
            session_factory, 1, status=AvailabilityStatus.IN_LAUNDRY, name_prefix="Laundry"
        )
        + _seed_items(
            session_factory, 1, status=AvailabilityStatus.STORED_AWAY, name_prefix="Stored"
        )
        + _seed_items(
            session_factory, 1, status=AvailabilityStatus.DONATED, name_prefix="Donated"
        )
        + _seed_items(
            session_factory, 1, status=AvailabilityStatus.DISCARDED, name_prefix="Discarded"
        )
    )

    resp = client.post("/api/v1/ai/outfit-suggestions", json={"occasion": "office", "count": 3})
    assert resp.status_code == 202
    job_id = resp.json()["id"]

    with session_factory() as db:
        job = AIJobRepository(db).get(job_id)
        assert job is not None
        catalog_ids = {entry["id"] for entry in job.input_data["catalog"]}
        assert catalog_ids == set(avail_ids)
        assert catalog_ids.isdisjoint(set(excluded_ids))


def test_outfit_suggestions_over_100_items_not_truncated(tmp_path: Path) -> None:
    client, session_factory = _make_app(tmp_path)
    ids = _seed_items(session_factory, 125, status=AvailabilityStatus.AVAILABLE)

    with session_factory() as db:
        all_avail = ClothingRepository(db).list_all_available()
        assert len(all_avail) == 125
        assert len(build_wardrobe_catalog(all_avail)) == 125

    resp = client.post("/api/v1/ai/outfit-suggestions", json={"count": 3})
    assert resp.status_code == 202
    job_id = resp.json()["id"]

    with session_factory() as db:
        job = AIJobRepository(db).get(job_id)
        assert job is not None
        assert len(job.input_data["catalog"]) == 125
        assert {entry["id"] for entry in job.input_data["catalog"]} == set(ids)


# --- Task 2 & 3: JSON format, missing model, malformed output, validation ---


def test_ollama_provider_suggest_outfits_requests_object_and_parses_valid(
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
                            "suggestions": [
                                {
                                    "title": "Smart Casual",
                                    "item_ids": ["shirt-1", "jeans-1"],
                                    "rationale": "Clean colour pairing.",
                                    "occasion_fit": "Office ready",
                                    "weather_fit": "Mild weather",
                                    "confidence": 0.88,
                                }
                            ]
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

    provider = OllamaProvider(Settings(env="test", data_dir=tmp_path))
    assert provider._text_model == "llama3.2:3b"
    suggestions = asyncio.run(
        provider.suggest_outfits(
            catalog=[
                {"id": "shirt-1", "name": "Shirt", "category": "Tops"},
                {"id": "jeans-1", "name": "Jeans", "category": "Bottoms"},
            ],
            request=OutfitSuggestionRequest(occasion="office", count=1),
        )
    )
    assert len(suggestions) == 1
    assert suggestions[0].item_ids == ["shirt-1", "jeans-1"]
    assert '"suggestions"' in captured_payloads[0]["messages"][1]["content"]


@pytest.mark.parametrize(
    "bad_content",
    [
        "not-json",
        json.dumps([{"title": "Bare array"}]),
        json.dumps({"wrong_key": []}),
        json.dumps({"suggestions": "not-a-list"}),
    ],
)
def test_ollama_provider_rejects_malformed_outfit_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_content: str
) -> None:
    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"message": {"content": bad_content}}

    class DummyAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self) -> DummyAsyncClient:
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, _url: str, json: dict) -> DummyResponse:
            return DummyResponse()

    monkeypatch.setattr(httpx, "AsyncClient", DummyAsyncClient)

    provider = OllamaProvider(Settings(env="test", data_dir=tmp_path))
    with pytest.raises(AIProviderError):
        asyncio.run(
            provider.suggest_outfits(
                catalog=[
                    {"id": "shirt-1", "category": "Tops"},
                    {"id": "jeans-1", "category": "Bottoms"},
                ],
                request=OutfitSuggestionRequest(count=1),
            )
        )


def test_ollama_provider_reports_missing_model_404_actionably(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class NotFoundResponse:
        status_code = 404

        def raise_for_status(self) -> None:
            request = httpx.Request("POST", "http://localhost:11434/api/chat")
            response = httpx.Response(404, request=request)
            raise httpx.HTTPStatusError("Not Found", request=request, response=response)

    class DummyAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self) -> DummyAsyncClient:
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, _url: str, json: dict) -> NotFoundResponse:
            return NotFoundResponse()

    monkeypatch.setattr(httpx, "AsyncClient", DummyAsyncClient)

    provider = OllamaProvider(
        Settings(env="test", data_dir=tmp_path, ollama_text_model="nonexistent:99b")
    )
    with pytest.raises(AIProviderError) as exc_info:
        asyncio.run(
            provider.suggest_outfits(
                catalog=[{"id": "a", "category": "Tops"}, {"id": "b", "category": "Bottoms"}],
                request=OutfitSuggestionRequest(count=1),
            )
        )
    msg = str(exc_info.value)
    assert "404" in msg
    assert "nonexistent:99b" in msg
    assert "ollama list" in msg
    assert "WARDROBEOS_OLLAMA_TEXT_MODEL" in msg


def test_outfit_workflow_rejects_duplicate_and_incompatible_items() -> None:
    class DuplicateProvider:
        async def suggest_outfits(self, *, catalog, request):
            return [
                OutfitSuggestion(
                    title="Dup",
                    item_ids=["shirt-1", "shirt-1"],
                    rationale="dup",
                    confidence=0.5,
                )
            ]

    with pytest.raises(OutfitSuggestionError) as exc_dup:
        asyncio.run(
            OutfitSuggestionWorkflow(DuplicateProvider()).run(
                catalog=[
                    {"id": "shirt-1", "category": "Tops"},
                    {"id": "jeans-1", "category": "Bottoms"},
                ],
                request=OutfitSuggestionRequest(count=1),
            )
        )
    assert exc_dup.value.code == "AI_DUPLICATE_ITEM_ID"

    class TwoBottomsProvider:
        async def suggest_outfits(self, *, catalog, request):
            return [
                OutfitSuggestion(
                    title="Two bottoms",
                    item_ids=["jeans-1", "chinos-1"],
                    rationale="bad",
                    confidence=0.4,
                )
            ]

    with pytest.raises(OutfitSuggestionError) as exc_compat:
        asyncio.run(
            OutfitSuggestionWorkflow(TwoBottomsProvider()).run(
                catalog=[
                    {"id": "jeans-1", "category": "Bottoms"},
                    {"id": "chinos-1", "category": "Bottoms"},
                ],
                request=OutfitSuggestionRequest(count=1),
            )
        )
    assert exc_compat.value.code == "AI_OUTFIT_INCOMPATIBLE"


def test_outfit_workflow_rejects_small_catalog_with_structured_error() -> None:
    class UnusedProvider:
        async def suggest_outfits(self, *, catalog, request):
            raise AssertionError("Should not call provider for small catalog")

    with pytest.raises(OutfitSuggestionError) as exc_info:
        asyncio.run(
            OutfitSuggestionWorkflow(UnusedProvider()).run(
                catalog=[{"id": "only-one", "category": "Tops"}],
                request=OutfitSuggestionRequest(count=1),
            )
        )
    assert exc_info.value.code == "AI_WARDROBE_TOO_SMALL"
    assert exc_info.value.status_code == 409


# --- Task 4: Apply workflow consistency & overrides ---


def test_apply_clothing_analysis_idempotent_and_preserves_overrides(tmp_path: Path) -> None:
    client, session_factory = _make_app(tmp_path)
    tmp_dir = tmp_path / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    # 1x1 valid PNG
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    source_name = "ai-source-apply-test.bin"
    (tmp_dir / source_name).write_bytes(png_bytes)

    with session_factory() as db:
        repo = AIJobRepository(db)
        job = repo.create(
            job_type="clothing_analysis",
            input_data={
                "source_filename": source_name,
                "original_filename": "shirt.png",
                "content_type": "image/png",
            },
            max_attempts=3,
        )
        repo.succeed(
            job,
            ClothingAnalysis(
                name="Original AI Name",
                category="tops",
                primary_color="blue",
            ).model_dump(mode="json"),
        )
        job_id = job.id

    overrides = json.dumps(
        {
            "name": "Manually Edited Shirt",
            "primary_color": "navy",
            "currency": "usd",
        }
    )
    first = client.post(
        f"/api/v1/ai/clothing-analysis/{job_id}/apply",
        data={"overrides_json": overrides},
    )
    assert first.status_code == 200
    body1 = first.json()
    assert body1["already_applied"] is False
    assert body1["item"]["name"] == "Manually Edited Shirt"
    assert body1["item"]["primary_color"] == "navy"
    assert body1["item"]["currency"] == "USD"

    second = client.post(
        f"/api/v1/ai/clothing-analysis/{job_id}/apply",
        data={"overrides_json": overrides},
    )
    assert second.status_code == 200
    body2 = second.json()
    assert body2["already_applied"] is True
    assert body2["item_id"] == body1["item_id"]
    assert body2["item"] is not None
    assert body2["item"]["id"] == body1["item_id"]

    with session_factory() as db:
        all_items = ClothingRepository(db).list_all_available()
        assert len(all_items) == 1


def test_build_payload_currency_override(tmp_path: Path) -> None:
    db_path = tmp_path / "currency_test.db"
    settings = Settings(
        env="test",
        data_dir=tmp_path,
        database_url=f"sqlite:///{db_path.as_posix()}",
    )
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    from app.database.base import Base

    Base.metadata.create_all(engine)
    with session_factory() as db:
        seed_database(db)
        workflow = ClothingAnalysisWorkflow(
            provider=OllamaProvider(settings),
            storage=None,  # type: ignore[arg-type]
            taxonomy=TaxonomyRepository(db),
            clothing=ClothingService(
                clothing_repo=ClothingRepository(db),
                taxonomy_repo=TaxonomyRepository(db),
                image_service=ImageService(
                    image_repo=None,  # type: ignore[arg-type]
                    clothing_repo=ClothingRepository(db),
                    storage=None,  # type: ignore[arg-type]
                    api_v1_prefix="/api/v1",
                ),
                api_v1_prefix="/api/v1",
            ),
            images=None,  # type: ignore[arg-type]
        )
        analysis = ClothingAnalysis(name="Shirt", category="tops")
        default_payload = workflow.build_payload(analysis)
        assert default_payload.currency == "INR"

        eur_payload = workflow.build_payload(analysis, overrides={"currency": "eur"})
        assert eur_payload.currency == "EUR"
    engine.dispose()
