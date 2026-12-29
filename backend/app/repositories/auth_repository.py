"""Persistence operations for accounts and bearer sessions."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import AuthSession, User


class AuthRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get_user_by_email(self, email: str) -> User | None:
        return self._db.scalar(select(User).where(User.email == email.lower()))

    def create_user(self, *, email: str, password_hash: str) -> User:
        user = User(email=email.lower(), password_hash=password_hash)
        self._db.add(user)
        self._db.commit()
        self._db.refresh(user)
        return user

    def create_session(self, *, user_id: str, token_hash: str, expires_at: datetime) -> AuthSession:
        session = AuthSession(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
        self._db.add(session)
        self._db.commit()
        self._db.refresh(session)
        return session

    def get_user_by_token_hash(self, token_hash: str) -> User | None:
        stmt = (
            select(User)
            .join(AuthSession, AuthSession.user_id == User.id)
            .where(
                AuthSession.token_hash == token_hash,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > datetime.now(tz=UTC),
                User.is_active.is_(True),
            )
        )
        return self._db.scalar(stmt)
