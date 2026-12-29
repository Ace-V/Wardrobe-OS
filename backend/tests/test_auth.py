"""Phase 2 account and bearer-session tests."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from app.core.config import BACKEND_DIR, Settings
from app.main import create_app


def test_register_login_and_current_user(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'auth.db').as_posix()}"
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")
    app = create_app(Settings(env="test", data_dir=tmp_path, database_url=db_url))
    with TestClient(app) as client:
        registered = client.post(
            "/api/v1/auth/register",
            json={"email": "person@example.com", "password": "correct horse battery"},
        )
        assert registered.status_code == 201
        body = registered.json()
        assert body["token_type"] == "bearer"
        assert body["user"]["email"] == "person@example.com"

        duplicate = client.post(
            "/api/v1/auth/register",
            json={"email": "person@example.com", "password": "correct horse battery"},
        )
        assert duplicate.status_code == 409

        login = client.post(
            "/api/v1/auth/login",
            json={"email": "person@example.com", "password": "correct horse battery"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]

        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["id"] == body["user"]["id"]

        invalid = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid"})
        assert invalid.status_code == 401
