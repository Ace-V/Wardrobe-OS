"""Centralized application configuration driven by environment variables."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ directory (config.py -> core/ -> app/ -> backend/)
BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional ``.env`` file."""

    model_config = SettingsConfigDict(
        env_prefix="WARDROBEOS_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application metadata
    app_name: str = "WardrobeOS Backend"
    app_version: str = "0.1.0"
    env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1, le=65535)
    api_v1_prefix: str = "/api/v1"

    # Local-first storage paths
    data_dir: Path = DEFAULT_DATA_DIR
    database_url: str | None = None
    media_dir: Path | None = None

    # SQLite tuning
    db_echo: bool = False
    db_busy_timeout_ms: int = Field(default=5000, ge=100)

    # Image storage policy (used by media pipeline in later milestones)
    max_upload_bytes: int = Field(default=26_214_400, ge=1)  # 25 MiB
    thumb_max_size: int = Field(default=320, ge=64, le=1024)
    medium_max_size: int = Field(default=1024, ge=256, le=4096)

    # Phase 2 account/session controls. Disabled keeps local development friction-free.
    auth_required: bool = False
    auth_session_ttl_hours: int = Field(default=720, ge=1, le=8760)
    free_ai_jobs_per_day: int = Field(default=20, ge=1, le=10000)

    # Local AI provider and durable worker settings
    ai_enabled: bool = True
    ai_provider: Literal["ollama", "disabled"] = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_vision_model: str = "qwen2.5vl:3b"
    ollama_text_model: str = "llama3.2:3b"
    ollama_think: bool | None = None
    ai_request_timeout_seconds: int = Field(default=120, ge=5, le=900)
    ai_worker_poll_seconds: float = Field(default=1.0, ge=0.1, le=60.0)
    ai_worker_max_attempts: int = Field(default=3, ge=1, le=10)

    # CORS origins for mobile dev tools and future web/desktop dashboard
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:8081",
            "http://localhost:19006",
            "http://localhost:5173",
            "http://localhost:3000",
        ]
    )

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["json", "console"] = "json"

    @field_validator("api_v1_prefix")
    @classmethod
    def normalize_api_prefix(cls, value: str) -> str:
        prefix = value.strip()
        if not prefix.startswith("/"):
            prefix = f"/{prefix}"
        return prefix.rstrip("/")

    @field_validator("data_dir", "media_dir", mode="before")
    @classmethod
    def resolve_path(cls, value: Any) -> Path | None:
        if value is None or value == "":
            return None
        path = Path(value)
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        return path

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in stripped.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return []

    @property
    def resolved_data_dir(self) -> Path:
        return self.data_dir.resolve()

    @property
    def resolved_media_dir(self) -> Path:
        if self.media_dir is not None:
            return self.media_dir.resolve()
        return (self.resolved_data_dir / "clothing_images").resolve()

    @property
    def originals_dir(self) -> Path:
        return self.resolved_media_dir

    @property
    def derived_dir(self) -> Path:
        return self.resolved_media_dir

    @property
    def thumbs_dir(self) -> Path:
        return self.resolved_media_dir

    @property
    def medium_dir(self) -> Path:
        return self.resolved_media_dir

    @property
    def tmp_dir(self) -> Path:
        return self.resolved_data_dir / "tmp"

    @property
    def backups_dir(self) -> Path:
        return self.resolved_data_dir / "backups"

    @property
    def logs_dir(self) -> Path:
        return self.resolved_data_dir / "logs"

    @property
    def default_sqlite_path(self) -> Path:
        return self.resolved_data_dir / "wardrobe.db"

    @property
    def effective_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{self.default_sqlite_path.as_posix()}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton application settings."""
    return Settings()
