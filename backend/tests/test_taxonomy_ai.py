"""Tests for Milestone 2: Ethnic Wear taxonomy, migration safety, and taxonomy-aware AI."""

from __future__ import annotations

import asyncio
import json
import shutil
import sqlite3
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from alembic import command
from alembic.config import Config
from app.ai.ollama_provider import OllamaProvider
from app.ai.prompts import (
    build_clothing_analysis_prompt,
    build_clothing_analysis_system,
    format_taxonomy_for_prompt,
)
from app.ai.schemas import ClothingAnalysis
from app.core.config import BACKEND_DIR, PROJECT_ROOT, Settings
from app.database.seed import seed_database
from app.database.session import create_db_engine, create_session_factory
from app.models import Category, ClothingItem, Subcategory
from app.repositories.clothing_repository import ClothingRepository
from app.repositories.taxonomy_repository import TaxonomyRepository
from app.services.clothing_service import ClothingService
from app.services.image_service import ImageService
from app.workflows.analyze_clothing import ClothingAnalysisWorkflow

EXPECTED_ETHNIC_SUBS = {
    "Kurtas",
    "Nehru Jackets",
    "Waistcoats",
    "Sherwanis",
    "Bandhgalas",
    "Ethnic Jackets",
    "Traditional Vests",
    "Ethnic Sets",
}


def _migrated_session(tmp_path: Path) -> tuple[Session, object, str]:
    db_path = tmp_path / "taxonomy_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    engine = create_db_engine(Settings(env="test", data_dir=tmp_path, database_url=db_url))
    session = create_session_factory(engine)()
    return session, engine, db_url


def test_ethnic_wear_root_category_and_subcategories_in_fresh_migration(tmp_path: Path) -> None:
    db, engine, _ = _migrated_session(tmp_path)
    try:
        ethnic = db.scalar(select(Category).where(Category.slug == "ethnic-wear"))
        assert ethnic is not None
        assert ethnic.parent_id is None
        sub_names = {sub.name for sub in ethnic.subcategories}
        assert sub_names == EXPECTED_ETHNIC_SUBS

        # Seeding after migration must be idempotent for Ethnic Wear.
        summary = seed_database(db)
        assert summary.categories_created == 6  # tops, bottoms, outerwear, footwear, acc, other
        assert summary.subcategories_created == 27  # 35 - 8 already added by migration
    finally:
        db.close()
        engine.dispose()


def test_migration_preserves_existing_items_and_legacy_subcategory_on_db_copy(
    tmp_path: Path,
) -> None:
    live_db = PROJECT_ROOT / "data" / "wardrobe.db"
    if not live_db.is_file():
        pytest.skip("No local wardrobe.db present")

    copy_path = tmp_path / "wardrobe_copy.db"
    shutil.copy2(live_db, copy_path)

    # Capture counts before migration.
    pre = sqlite3.connect(copy_path)
    pre_items = pre.execute("SELECT count(*) FROM clothing_items").fetchone()[0]
    pre_images = pre.execute("SELECT count(*) FROM clothing_images").fetchone()[0]
    pre_tops_row = pre.execute("SELECT id FROM categories WHERE slug='tops'").fetchone()
    if pre_tops_row is None:
        pre.close()
        pytest.skip("Local wardrobe.db does not contain the seeded taxonomy")
    pre_tops_id = pre_tops_row[0]
    pre.close()

    db_url = f"sqlite:///{copy_path.as_posix()}"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    post = sqlite3.connect(copy_path)
    post_items = post.execute("SELECT count(*) FROM clothing_items").fetchone()[0]
    post_images = post.execute("SELECT count(*) FROM clothing_images").fetchone()[0]
    post_tops_id = post.execute("SELECT id FROM categories WHERE slug='tops'").fetchone()[0]
    ethnic_row = post.execute(
        "SELECT id, parent_id FROM categories WHERE slug='ethnic-wear'"
    ).fetchone()
    assert ethnic_row is not None
    ethnic_id, parent_id = ethnic_row
    assert parent_id is None

    # All 8 subcategories exist under root Ethnic Wear.
    subs = {
        row[0]
        for row in post.execute(
            "SELECT name FROM subcategories WHERE category_id=?", (ethnic_id,)
        ).fetchall()
    }
    assert subs == EXPECTED_ETHNIC_SUBS

    # Existing legacy 'Other > Ethnic Wear' subcategory row is preserved.
    legacy = post.execute(
        "SELECT s.id FROM subcategories s "
        "JOIN categories c ON s.category_id=c.id "
        "WHERE c.slug='other' AND s.slug='ethnic-wear'"
    ).fetchone()
    assert legacy is not None

    # No items or images lost, existing category IDs preserved.
    assert post_items == pre_items
    assert post_images == pre_images
    assert post_tops_id == pre_tops_id
    post.close()

    # Re-running upgrade head is a no-op (idempotent).
    command.upgrade(cfg, "head")


def test_dynamic_taxonomy_prompt_contains_live_categories_and_ethnic_guidance() -> None:
    taxonomy = [
        {"name": "Tops", "subcategories": [{"name": "T-Shirts"}, {"name": "Shirts"}]},
        {
            "name": "Ethnic Wear",
            "subcategories": [{"name": "Kurtas"}, {"name": "Nehru Jackets"}],
        },
    ]
    formatted = format_taxonomy_for_prompt(taxonomy)
    assert "Ethnic Wear: Kurtas, Nehru Jackets" in formatted
    assert "Tops: T-Shirts, Shirts" in formatted
    assert "Never invent a category" in formatted

    system_prompt = build_clothing_analysis_system(taxonomy)
    assert "Nehru Jackets" in system_prompt
    assert "Kurtas" in system_prompt
    assert "exact fibre composition" in system_prompt

    user_prompt = build_clothing_analysis_prompt(taxonomy)
    assert "Ethnic Wear: Kurtas, Nehru Jackets" in user_prompt


def test_ollama_provider_injects_taxonomy_into_chat_payload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: list[dict] = []

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "message": {
                    "content": json.dumps(
                        {
                            "name": "Yellow Nehru Jacket",
                            "category": "Ethnic Wear",
                            "subcategory": "Nehru Jackets",
                            "primary_color": "yellow",
                            "fabric": None,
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
            captured.append(json)
            return DummyResponse()

    monkeypatch.setattr(httpx, "AsyncClient", DummyAsyncClient)

    img = tmp_path / "nehru.jpg"
    img.write_bytes(b"fake")
    taxonomy = [
        {"name": "Ethnic Wear", "subcategories": [{"name": "Nehru Jackets"}, {"name": "Kurtas"}]}
    ]
    provider = OllamaProvider(Settings(env="test", data_dir=tmp_path))
    result = asyncio.run(provider.analyze_clothing_image(img, taxonomy=taxonomy))
    assert result.category == "Ethnic Wear"
    assert result.subcategory == "Nehru Jackets"
    assert result.fabric is None
    assert "Ethnic Wear: Nehru Jackets, Kurtas" in captured[0]["messages"][0]["content"]
    assert "Ethnic Wear: Nehru Jackets, Kurtas" in captured[0]["messages"][1]["content"]


def test_workflow_maps_ethnic_items_and_falls_back_safely_for_unknowns(tmp_path: Path) -> None:
    db, engine, _ = _migrated_session(tmp_path)
    try:
        seed_database(db)
        workflow = ClothingAnalysisWorkflow(
            provider=OllamaProvider(Settings(env="test", data_dir=tmp_path)),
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

        # Nehru jacket maps to Ethnic Wear > Nehru Jackets.
        nehru_payload = workflow.build_payload(
            ClothingAnalysis(
                name="Yellow Nehru Jacket",
                category="Ethnic Wear",
                subcategory="Nehru Jackets",
            )
        )
        ethnic_cat = db.scalar(select(Category).where(Category.slug == "ethnic-wear"))
        nehru_sub = db.scalar(select(Subcategory).where(Subcategory.slug == "nehru-jackets"))
        assert ethnic_cat is not None and nehru_sub is not None
        assert nehru_payload.category_id == ethnic_cat.id
        assert nehru_payload.subcategory_id == nehru_sub.id

        # Kurta maps to Ethnic Wear > Kurtas.
        kurta_payload = workflow.build_payload(
            ClothingAnalysis(name="Beige Kurta", category="Ethnic Wear", subcategory="Kurtas")
        )
        kurta_sub = db.scalar(select(Subcategory).where(Subcategory.slug == "kurtas"))
        assert kurta_sub is not None
        assert kurta_payload.category_id == ethnic_cat.id
        assert kurta_payload.subcategory_id == kurta_sub.id

        # Unknown category and subcategory do NOT raise HTTP 400; record warnings instead.
        unknown_payload = workflow.build_payload(
            ClothingAnalysis(
                name="Mystery Garment",
                category="Spacewear",
                subcategory="Lunar Tunic",
            )
        )
        other_cat = db.scalar(select(Category).where(Category.slug == "other"))
        assert other_cat is not None
        assert unknown_payload.category_id == other_cat.id
        assert unknown_payload.subcategory_id is None
        warnings = unknown_payload.ai_metadata["warnings"]
        assert any("Spacewear" in w for w in warnings)
        assert any("Lunar Tunic" in w for w in warnings)

        # Existing items remain queryable.
        assert db.query(ClothingItem).count() == 0
    finally:
        db.close()
        engine.dispose()
