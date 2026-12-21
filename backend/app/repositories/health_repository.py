"""Repository for database connectivity checks."""

from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class HealthRepository:
    """Encapsulates database queries used by health checks."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def ping(self) -> bool:
        """Execute a lightweight query to verify database connectivity."""
        try:
            self._db.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            logger.exception("Database health check ping failed")
            return False
