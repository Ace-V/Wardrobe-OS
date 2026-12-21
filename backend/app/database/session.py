"""SQLAlchemy 2.0 engine and session management with SQLite WAL/FK pragmas."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    """Create the parent directory for file-backed SQLite databases."""
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        return
    if not url.database or url.database == ":memory:":
        return
    Path(url.database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def _register_sqlite_pragmas(engine: Engine, busy_timeout_ms: int) -> None:
    """Apply recommended SQLite pragmas on every new DBAPI connection."""

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.execute("PRAGMA journal_mode = WAL")
            cursor.execute("PRAGMA synchronous = NORMAL")
            cursor.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
            cursor.execute("PRAGMA temp_store = MEMORY")
        finally:
            cursor.close()


def create_db_engine(settings: Settings) -> Engine:
    """Create a configured SQLAlchemy 2.0 engine for the provided settings."""
    database_url = settings.effective_database_url
    _ensure_sqlite_parent_dir(database_url)

    is_sqlite = make_url(database_url).get_backend_name() == "sqlite"
    connect_args: dict[str, Any] = {}
    if is_sqlite:
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = max(1.0, settings.db_busy_timeout_ms / 1000.0)

    engine = create_engine(
        database_url,
        echo=settings.db_echo,
        future=True,
        connect_args=connect_args,
    )

    if is_sqlite:
        _register_sqlite_pragmas(engine, settings.db_busy_timeout_ms)

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a SQLAlchemy session factory bound to ``engine``."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def session_generator(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Yield a scoped database session and ensure it is always closed."""
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
