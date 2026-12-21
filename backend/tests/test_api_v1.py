"""End-to-end integration tests for Milestone 3 REST APIs (/api/v1)."""

from __future__ import annotations

import io
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from alembic import command
from alembic.config import Config
from app.core.config import BACKEND_DIR, Settings
from app.database.seed import seed_database
from app.main import create_app
from app.models import Occasion, Season


def _make_image_bytes(fmt: str = "JPEG", size: tuple[int, int] = (640, 480)) -> bytes:
    color = (40, 90, 160)
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture()
def api_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    data_dir = tmp_path / "data"
    db_url = f"sqlite:///{(data_dir / 'wardrobe_api.db').as_posix()}"

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    settings = Settings(
        env="test",
        data_dir=data_dir,
        database_url=db_url,
        max_upload_bytes=512 * 1024,  # 512 KiB for oversized test
        log_level="WARNING",
        log_format="console",
    )
    app = create_app(settings=settings)
    with app.state.session_factory() as session:
        seed_database(session)

    with TestClient(app) as client:
        yield client


def _get_seeded_ids(client: TestClient) -> dict[str, str]:
    cats = client.get("/api/v1/categories").json()
    tops = next(c for c in cats if c["slug"] == "tops")
    bottoms = next(c for c in cats if c["slug"] == "bottoms")
    shirts = next(s for s in tops["subcategories"] if s["slug"] == "shirts")
    jeans = next(s for s in bottoms["subcategories"] if s["slug"] == "jeans")

    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        summer = session.scalar(select(Season).where(Season.slug == "summer"))
        winter = session.scalar(select(Season).where(Season.slug == "winter"))
        casual = session.scalar(select(Occasion).where(Occasion.slug == "casual"))
        formal = session.scalar(select(Occasion).where(Occasion.slug == "formal"))

    return {
        "tops_id": tops["id"],
        "bottoms_id": bottoms["id"],
        "shirts_id": shirts["id"],
        "jeans_id": jeans["id"],
        "summer_id": summer.id,
        "winter_id": winter.id,
        "casual_id": casual.id,
        "formal_id": formal.id,
    }


def test_categories_hierarchy_and_not_found(api_client: TestClient) -> None:
    res = api_client.get("/api/v1/categories")
    assert res.status_code == 200
    cats = res.json()
    assert len(cats) == 6
    tops = next(c for c in cats if c["slug"] == "tops")
    assert len(tops["subcategories"]) == 6

    single = api_client.get(f"/api/v1/categories/{tops['id']}")
    assert single.status_code == 200
    assert single.json()["name"] == "Tops"

    missing = api_client.get("/api/v1/categories/non-existent-id")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    seasons = api_client.get("/api/v1/seasons")
    assert seasons.status_code == 200
    assert len(seasons.json()) == 5

    occasions = api_client.get("/api/v1/occasions")
    assert occasions.status_code == 200
    assert len(occasions.json()) == 8


def test_brands_crud_and_duplicate_prevention(api_client: TestClient) -> None:
    create = api_client.post(
        "/api/v1/brands",
        json={"name": "Uniqlo", "website": "https://uniqlo.com"},
    )
    assert create.status_code == 201
    brand = create.json()
    assert brand["slug"] == "uniqlo"

    # Case-insensitive duplicate rejected
    dup = api_client.post("/api/v1/brands", json={"name": "uniqlo"})
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_BRAND"

    # List & update
    listed = api_client.get("/api/v1/brands?q=uni")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    updated = api_client.put(
        f"/api/v1/brands/{brand['id']}",
        json={"name": "Uniqlo Japan", "notes": "Basics"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Uniqlo Japan"

    # Delete & 404
    deleted = api_client.delete(f"/api/v1/brands/{brand['id']}")
    assert deleted.status_code == 204
    assert api_client.delete(f"/api/v1/brands/{brand['id']}").status_code == 404


def test_clothing_crud_search_filter_sort_and_pagination(api_client: TestClient) -> None:
    ids = _get_seeded_ids(api_client)
    brand_a = api_client.post("/api/v1/brands", json={"name": "Brand A"}).json()
    brand_b = api_client.post("/api/v1/brands", json={"name": "Brand B"}).json()

    # Create two clothing items
    item1_res = api_client.post(
        "/api/v1/clothing",
        json={
            "name": "Navy Linen Shirt",
            "description": "Summer staple",
            "category_id": ids["tops_id"],
            "subcategory_id": ids["shirts_id"],
            "brand_id": brand_a["id"],
            "primary_color": "Navy",
            "secondary_color": "White",
            "pattern": "Solid",
            "fabric": "Linen",
            "fit": "Relaxed",
            "purchase_date": "2026-06-01",
            "purchase_price": "2499.00",
            "currency": "INR",
            "availability_status": "AVAILABLE",
            "season_ids": [ids["summer_id"]],
            "occasion_ids": [ids["casual_id"], ids["formal_id"]],
        },
    )
    assert item1_res.status_code == 201
    item1 = item1_res.json()
    assert item1["name"] == "Navy Linen Shirt"
    assert len(item1["seasons"]) == 1
    assert len(item1["occasions"]) == 2

    item2_res = api_client.post(
        "/api/v1/clothing",
        json={
            "name": "Indigo Selvedge Jeans",
            "category_id": ids["bottoms_id"],
            "subcategory_id": ids["jeans_id"],
            "brand_id": brand_b["id"],
            "primary_color": "Indigo",
            "purchase_price": "4999.00",
            "availability_status": "IN_LAUNDRY",
            "season_ids": [ids["winter_id"]],
            "occasion_ids": [ids["casual_id"]],
        },
    )
    assert item2_res.status_code == 201
    item2 = item2_res.json()

    # Invalid subcategory mismatch
    bad_sub = api_client.post(
        "/api/v1/clothing",
        json={
            "name": "Mismatch",
            "category_id": ids["tops_id"],
            "subcategory_id": ids["jeans_id"],
        },
    )
    assert bad_sub.status_code == 400
    assert bad_sub.json()["error"]["code"] == "INVALID_SUBCATEGORY"

    # Search & filters
    assert api_client.get("/api/v1/clothing?q=linen").json()["total"] == 1
    assert api_client.get(f"/api/v1/clothing?category_id={ids['tops_id']}").json()["total"] == 1
    assert api_client.get(f"/api/v1/clothing?subcategory_id={ids['jeans_id']}").json()["total"] == 1
    assert api_client.get(f"/api/v1/clothing?brand_id={brand_b['id']}").json()["total"] == 1
    assert api_client.get("/api/v1/clothing?color=white").json()["total"] == 1
    assert api_client.get(f"/api/v1/clothing?season_id={ids['summer_id']}").json()["total"] == 1
    assert api_client.get(f"/api/v1/clothing?occasion_id={ids['formal_id']}").json()["total"] == 1
    assert api_client.get("/api/v1/clothing?availability_status=IN_LAUNDRY").json()["total"] == 1

    # Pagination & sorting
    page1 = api_client.get(
        "/api/v1/clothing?sort_by=purchase_price&sort_order=desc&page=1&page_size=1"
    ).json()
    assert page1["total"] == 2
    assert page1["total_pages"] == 2
    assert page1["has_next"] is True
    assert page1["items"][0]["id"] == item2["id"]

    # PATCH partial update
    patched = api_client.patch(
        f"/api/v1/clothing/{item1['id']}",
        json={"availability_status": "STORED_AWAY", "primary_color": "Dark Navy"},
    )
    assert patched.status_code == 200
    assert patched.json()["availability_status"] == "STORED_AWAY"
    assert patched.json()["primary_color"] == "Dark Navy"
    assert patched.json()["name"] == "Navy Linen Shirt"

    # PUT full update
    replaced = api_client.put(
        f"/api/v1/clothing/{item1['id']}",
        json={
            "name": "Dark Navy Linen Shirt",
            "category_id": ids["tops_id"],
            "subcategory_id": ids["shirts_id"],
            "brand_id": brand_a["id"],
            "availability_status": "AVAILABLE",
            "season_ids": [],
            "occasion_ids": [ids["casual_id"]],
        },
    )
    assert replaced.status_code == 200
    assert replaced.json()["name"] == "Dark Navy Linen Shirt"
    assert replaced.json()["seasons"] == []

    # Invalid ID -> 404
    assert api_client.get("/api/v1/clothing/missing-id").status_code == 404

    # Dashboard summary
    summary = api_client.get("/api/v1/dashboard/summary").json()
    assert summary["total_items"] == 2
    assert summary["total_categories"] == 6
    assert summary["availability_distribution"]["AVAILABLE"] == 1
    assert summary["availability_distribution"]["IN_LAUNDRY"] == 1
    assert len(summary["recently_added"]) == 2
    assert len(summary["recently_updated"]) == 2

    # Delete item
    assert api_client.delete(f"/api/v1/clothing/{item2['id']}").status_code == 204
    assert api_client.get(f"/api/v1/clothing/{item2['id']}").status_code == 404


def test_image_upload_validation_primary_promotion_and_cleanup(api_client: TestClient) -> None:
    ids = _get_seeded_ids(api_client)
    item = api_client.post(
        "/api/v1/clothing",
        json={"name": "White Tee", "category_id": ids["tops_id"]},
    ).json()
    item_id = item["id"]

    # Reject non-image upload
    bad_type = api_client.post(
        f"/api/v1/clothing/{item_id}/images",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_type.status_code == 415

    # Reject oversized upload (> 512 KiB in test settings)
    oversized = api_client.post(
        f"/api/v1/clothing/{item_id}/images",
        files={"file": ("huge.jpg", b"\xff" * (600 * 1024), "image/jpeg")},
    )
    assert oversized.status_code == 413

    # Upload first image (JPEG) -> auto-primary
    jpeg_bytes = _make_image_bytes("JPEG", (800, 600))
    img1_res = api_client.post(
        f"/api/v1/clothing/{item_id}/images",
        files={"file": ("front.jpg", jpeg_bytes, "image/jpeg")},
        data={"image_type": "FRONT"},
    )
    assert img1_res.status_code == 201
    img1 = img1_res.json()
    assert img1["is_primary"] is True
    assert img1["image_format"] == "JPEG"
    assert img1["width"] == 800
    assert img1["height"] == 600
    assert "file_path" not in img1  # never expose raw disk paths

    # Upload second image (PNG) with is_primary=true -> demotes first
    png_bytes = _make_image_bytes("PNG", (500, 500))
    img2_res = api_client.post(
        f"/api/v1/clothing/{item_id}/images",
        files={"file": ("back.png", png_bytes, "image/png")},
        data={"image_type": "BACK", "is_primary": "true"},
    )
    assert img2_res.status_code == 201
    img2 = img2_res.json()
    assert img2["is_primary"] is True

    # Upload third image (WebP)
    webp_bytes = _make_image_bytes("WEBP", (400, 400))
    img3_res = api_client.post(
        f"/api/v1/clothing/{item_id}/images",
        files={"file": ("detail.webp", webp_bytes, "image/webp")},
        data={"image_type": "DETAIL"},
    )
    assert img3_res.status_code == 201

    images = api_client.get(f"/api/v1/clothing/{item_id}/images").json()
    assert len(images) == 3
    primary_count = sum(1 for i in images if i["is_primary"])
    assert primary_count == 1
    assert images[0]["id"] == img2["id"]

    # Fetch original and generated WebP thumbnail
    orig = api_client.get(img2["image_url"])
    assert orig.status_code == 200
    assert orig.headers["content-type"] == "image/png"

    thumb = api_client.get(img2["thumbnail_url"])
    assert thumb.status_code == 200
    assert thumb.headers["content-type"] == "image/webp"

    # Delete primary image -> promotes another remaining image
    assert api_client.delete(f"/api/v1/clothing/{item_id}/images/{img2['id']}").status_code == 204
    remaining = api_client.get(f"/api/v1/clothing/{item_id}/images").json()
    assert len(remaining) == 2
    assert sum(1 for i in remaining if i["is_primary"]) == 1
    assert api_client.get(img2["image_url"]).status_code == 404

    # Deleting clothing item cleans up remaining files and empty item dirs on disk
    storage = api_client.app.state.storage  # type: ignore[attr-defined]
    assert api_client.delete(f"/api/v1/clothing/{item_id}").status_code == 204
    assert list(storage.media_dir.rglob("*.*")) == []
    assert not (storage.media_dir / item_id).exists()


def test_image_storage_layout_patch_and_replace(api_client: TestClient) -> None:
    ids = _get_seeded_ids(api_client)
    item = api_client.post(
        "/api/v1/clothing",
        json={"name": "Denim Jacket", "category_id": ids["tops_id"]},
    ).json()
    item_id = item["id"]

    # Upload initial PNG
    png_bytes = _make_image_bytes("PNG", (600, 800))
    uploaded = api_client.post(
        f"/api/v1/clothing/{item_id}/images",
        files={"file": ("front.png", png_bytes, "image/png")},
        data={"image_type": "FRONT"},
    ).json()
    img_id = uploaded["id"]

    # Verify per-item storage layout: clothing_images/<item_id>/original & thumbnails
    storage = api_client.app.state.storage  # type: ignore[attr-defined]
    assert (storage.media_dir / item_id / "original" / f"{img_id}.png").is_file()
    assert (storage.media_dir / item_id / "thumbnails" / f"{img_id}.webp").is_file()

    # Upload second image and promote it via PATCH
    jpg_bytes = _make_image_bytes("JPEG", (400, 400))
    second = api_client.post(
        f"/api/v1/clothing/{item_id}/images",
        files={"file": ("detail.jpg", jpg_bytes, "image/jpeg")},
        data={"image_type": "OTHER"},
    ).json()
    patched = api_client.patch(
        f"/api/v1/clothing/{item_id}/images/{second['id']}",
        json={"image_type": "DETAIL", "is_primary": True},
    )
    assert patched.status_code == 200
    assert patched.json()["image_type"] == "DETAIL"
    assert patched.json()["is_primary"] is True

    # Replace first image (PNG -> JPEG) via PUT
    replacement_bytes = _make_image_bytes("JPEG", (1000, 750))
    replaced = api_client.put(
        f"/api/v1/clothing/{item_id}/images/{img_id}",
        files={"file": ("front_v2.jpg", replacement_bytes, "image/jpeg")},
        data={"image_type": "BACK"},
    )
    assert replaced.status_code == 200
    rep_json = replaced.json()
    assert rep_json["id"] == img_id
    assert rep_json["image_format"] == "JPEG"
    assert rep_json["width"] == 1000
    assert rep_json["height"] == 750
    assert rep_json["image_type"] == "BACK"
    assert not (storage.media_dir / item_id / "original" / f"{img_id}.png").exists()
    assert (storage.media_dir / item_id / "original" / f"{img_id}.jpg").is_file()
    assert (storage.media_dir / item_id / "thumbnails" / f"{img_id}.webp").is_file()

    # Clean up
    assert api_client.delete(f"/api/v1/clothing/{item_id}").status_code == 204
    assert not (storage.media_dir / item_id).exists()


def test_openapi_documents_all_v1_endpoints(api_client: TestClient) -> None:
    schema = api_client.get("/openapi.json").json()
    paths = set(schema["paths"].keys())
    expected = {
        "/api/v1/health",
        "/api/v1/clothing",
        "/api/v1/clothing/{item_id}",
        "/api/v1/categories",
        "/api/v1/categories/{category_id}",
        "/api/v1/brands",
        "/api/v1/brands/{brand_id}",
        "/api/v1/seasons",
        "/api/v1/occasions",
        "/api/v1/clothing/{item_id}/images",
        "/api/v1/clothing/{item_id}/images/{image_id}",
        "/api/v1/media/{image_id}/{variant}",
        "/api/v1/dashboard/summary",
    }
    assert expected.issubset(paths)
