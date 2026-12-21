"""Tests for health check, error handling, request ID, and CORS."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.deps import get_health_service
from app.core.config import Settings
from app.main import create_app
from app.repositories.health_repository import HealthRepository
from app.services.health_service import HealthService


def test_health_check_returns_ok(client: TestClient, test_settings: Settings) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers

    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "wardrobeos-backend"
    assert data["version"] == test_settings.app_version
    assert data["database"] == "ok"
    assert "timestamp" in data


def test_health_check_echoes_request_id(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "req_custom_123"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req_custom_123"


def test_sqlite_pragmas_enabled(client: TestClient) -> None:
    session_factory = client.app.state.session_factory  # type: ignore[attr-defined]
    with session_factory() as db:
        fk = db.execute(text("PRAGMA foreign_keys")).scalar_one()
        journal_mode = db.execute(text("PRAGMA journal_mode")).scalar_one()
    assert fk == 1
    assert str(journal_mode).lower() == "wal"


def test_not_found_uses_standard_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "NOT_FOUND"
    assert "request_id" in body["error"]


def test_health_check_returns_503_when_db_fails(test_settings: Settings) -> None:
    class FailingHealthRepository(HealthRepository):
        def __init__(self) -> None:
            pass

        def ping(self) -> bool:
            return False

    app = create_app(settings=test_settings)
    app.dependency_overrides[get_health_service] = lambda: HealthService(
        repository=FailingHealthRepository(),
        settings=test_settings,
    )
    with TestClient(app) as failing_client:
        response = failing_client.get("/api/v1/health")

    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "degraded"
    assert data["database"] == "error"
