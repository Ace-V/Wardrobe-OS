"""Milestone 7 audit tests: storage integrity, rollback safety, originals, and edge cases."""

from __future__ import annotations

import io
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from alembic import command
from alembic.config import Config
from app.core.config import BACKEND_DIR, Settings
from app.database.seed import seed_database
from app.main import create_app
from app.models import ClothingImage, Occasion, Season
from app.repositories.image_repository import ImageRepository
from app.services.storage_integrity import check_storage_integrity


def _make_image_bytes(
    fmt: str = "JPEG",
    size: tuple[int, int] = (640, 480),
    color: tuple[int, int, int] = (30, 80, 140),
) -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format=fmt, quality=92)
    return buf.getvalue()


@pytest.fixture()
def audit_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    data_dir = tmp_path / "data"
    db_url = f"sqlite:///{(data_dir / 'audit.db').as_posix()}"

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    settings = Settings(
        env="test",
        data_dir=data_dir,
        database_url=db_url,
        log_level="WARNING",
        log_format="console",
    )
    app = create_app(settings=settings)
    with app.state.session_factory() as session:
        seed_database(session)

    with TestClient(app) as client:
        yield client


def test_original_image_preserved_byte_for_byte_and_cache_headers(
    audit_client: TestClient,
) -> None:
    cats = audit_client.get("/api/v1/categories").json()
    tops = next(c for c in cats if c["slug"] == "tops")
    item = audit_client.post(
        "/api/v1/clothing",
        json={"name": "Canvas Overshirt", "category_id": tops["id"]},
    ).json()

    original_bytes = _make_image_bytes("JPEG", (900, 1200), (90, 100, 80))
    uploaded = audit_client.post(
        f"/api/v1/clothing/{item['id']}/images",
        files={"file": ("overshirt.jpg", original_bytes, "image/jpeg")},
        data={"image_type": "FRONT"},
    )
    assert uploaded.status_code == 201
    image_meta = uploaded.json()

    fetched = audit_client.get(image_meta["image_url"])
    assert fetched.status_code == 200
    assert fetched.content == original_bytes
    assert fetched.headers["x-content-type-options"] == "nosniff"
    assert "must-revalidate" in fetched.headers["cache-control"]


def test_corrupt_image_upload_leaves_no_files_or_db_rows(audit_client: TestClient) -> None:
    cats = audit_client.get("/api/v1/categories").json()
    tops = next(c for c in cats if c["slug"] == "tops")
    item = audit_client.post(
        "/api/v1/clothing",
        json={"name": "Corrupt Test", "category_id": tops["id"]},
    ).json()

    res = audit_client.post(
        f"/api/v1/clothing/{item['id']}/images",
        files={"file": ("fake.jpg", b"not-a-real-jpeg", "image/jpeg")},
    )
    assert res.status_code == 415

    storage = audit_client.app.state.storage  # type: ignore[attr-defined]
    assert list(storage.media_dir.rglob("*.*")) == []
    assert audit_client.get(f"/api/v1/clothing/{item['id']}/images").json() == []


def test_replace_image_rolls_back_files_when_db_commit_fails(
    audit_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    cats = audit_client.get("/api/v1/categories").json()
    tops = next(c for c in cats if c["slug"] == "tops")
    item = audit_client.post(
        "/api/v1/clothing",
        json={"name": "Rollback Jacket", "category_id": tops["id"]},
    ).json()

    first_bytes = _make_image_bytes("JPEG", (500, 500), (20, 20, 20))
    uploaded = audit_client.post(
        f"/api/v1/clothing/{item['id']}/images",
        files={"file": ("v1.jpg", first_bytes, "image/jpeg")},
    ).json()
    first_thumb = audit_client.get(uploaded["thumbnail_url"]).content

    def failing_update(*_args: object, **_kwargs: object) -> None:
        raise OperationalError("UPDATE", {}, Exception("simulated disk lock"))

    monkeypatch.setattr(ImageRepository, "update", failing_update)

    second_bytes = _make_image_bytes("JPEG", (700, 700), (200, 50, 50))
    failed_replace = audit_client.put(
        f"/api/v1/clothing/{item['id']}/images/{uploaded['id']}",
        files={"file": ("v2.jpg", second_bytes, "image/jpeg")},
    )
    assert failed_replace.status_code == 500

    # Original and thumbnail bytes must be restored identically after rollback
    assert audit_client.get(uploaded["image_url"]).content == first_bytes
    assert audit_client.get(uploaded["thumbnail_url"]).content == first_thumb


def test_storage_integrity_utility_detects_orphans_missing_and_tmp(
    audit_client: TestClient,
) -> None:
    cats = audit_client.get("/api/v1/categories").json()
    tops = next(c for c in cats if c["slug"] == "tops")
    item = audit_client.post(
        "/api/v1/clothing",
        json={"name": "Integrity Tee", "category_id": tops["id"]},
    ).json()

    uploaded = audit_client.post(
        f"/api/v1/clothing/{item['id']}/images",
        files={"file": ("tee.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    ).json()

    storage = audit_client.app.state.storage  # type: ignore[attr-defined]
    session_factory = audit_client.app.state.session_factory  # type: ignore[attr-defined]

    # Clean state
    with session_factory() as session:
        clean_report = check_storage_integrity(session, storage)
    assert clean_report.is_healthy is True
    assert clean_report.total_db_images == 1
    assert clean_report.total_disk_files == 2

    # Inject orphan file, stale tmp file, and remove thumbnail
    orphan_path = storage.media_dir / "orphan_folder" / "stray.jpg"
    orphan_path.parent.mkdir(parents=True, exist_ok=True)
    orphan_path.write_bytes(b"stray")

    tmp_path = storage.tmp_dir / "unfinished.upload"
    tmp_path.write_bytes(b"partial")

    with session_factory() as session:
        db_img = session.get(ClothingImage, uploaded["id"])
        assert db_img is not None
        thumb_path = storage.resolve_media_path(
            f"{db_img.clothing_item_id}/thumbnails/{db_img.id}.webp"
        )
        thumb_path.unlink()
        dirty_report = check_storage_integrity(session, storage)

    assert dirty_report.is_healthy is False
    assert dirty_report.orphaned_files == ["orphan_folder/stray.jpg"]
    assert dirty_report.stale_tmp_files == ["unfinished.upload"]
    assert len(dirty_report.missing_thumbnails) == 1
    assert dirty_report.missing_originals == []


def test_patch_rejects_null_for_required_fields_and_multi_filter_search(
    audit_client: TestClient,
) -> None:
    cats = audit_client.get("/api/v1/categories").json()
    tops = next(c for c in cats if c["slug"] == "tops")

    with audit_client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        summer = session.scalar(select(Season).where(Season.slug == "summer"))
        casual = session.scalar(select(Occasion).where(Occasion.slug == "casual"))

    item = audit_client.post(
        "/api/v1/clothing",
        json={
            "name": "Sage Cotton Polo",
            "category_id": tops["id"],
            "primary_color": "Sage",
            "availability_status": "AVAILABLE",
            "season_ids": [summer.id],
            "occasion_ids": [casual.id],
        },
    ).json()

    for bad_field in ("name", "category_id", "currency", "availability_status"):
        res = audit_client.patch(f"/api/v1/clothing/{item['id']}", json={bad_field: None})
        assert res.status_code == 400

    filtered = audit_client.get(
        "/api/v1/clothing",
        params={
            "q": "polo",
            "category_id": tops["id"],
            "color": "sage",
            "season_id": summer.id,
            "occasion_id": casual.id,
            "availability_status": "AVAILABLE",
        },
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1


def test_alembic_upgrade_downgrade_upgrade_round_trip(tmp_path: Path) -> None:
    db_path = tmp_path / "roundtrip.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")
    assert db_path.is_file()
