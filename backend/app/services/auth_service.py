"""Password and bearer-session service using the Python standard library."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from app.core.config import Settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.models.user import User
from app.repositories.auth_repository import AuthRepository
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserResponse

_PBKDF2_ROUNDS = 210_000


def _hash_password(password: str, salt: bytes | None = None) -> str:
    actual_salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), actual_salt, _PBKDF2_ROUNDS
    )
    encoded_salt = base64.urlsafe_b64encode(actual_salt).decode()
    encoded_digest = base64.urlsafe_b64encode(digest).decode()
    return f"pbkdf2_sha256${_PBKDF2_ROUNDS}${encoded_salt}${encoded_digest}"


def _verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt_value, digest_value = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256" or int(rounds) != _PBKDF2_ROUNDS:
            return False
        salt = base64.urlsafe_b64decode(salt_value.encode())
        expected = _hash_password(password, salt).split("$", 3)[3]
        return hmac.compare_digest(expected, digest_value)
    except (ValueError, TypeError):
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AuthService:
    def __init__(self, repository: AuthRepository, settings: Settings) -> None:
        self._repository = repository
        self._settings = settings

    def _response(self, user: User) -> AuthResponse:
        token = secrets.token_urlsafe(48)
        expires_at = datetime.now(tz=UTC) + timedelta(hours=self._settings.auth_session_ttl_hours)
        self._repository.create_session(
            user_id=user.id, token_hash=_token_hash(token), expires_at=expires_at
        )
        return AuthResponse(
            access_token=token,
            expires_at=expires_at,
            user=UserResponse.model_validate(user, from_attributes=True),
        )

    def register(self, payload: RegisterRequest) -> AuthResponse:
        if self._repository.get_user_by_email(payload.email) is not None:
            raise ConflictError("An account with this email already exists.", code="EMAIL_EXISTS")
        user = self._repository.create_user(
            email=payload.email, password_hash=_hash_password(payload.password)
        )
        return self._response(user)

    def login(self, payload: LoginRequest) -> AuthResponse:
        user = self._repository.get_user_by_email(payload.email)
        if user is None or not _verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Email or password is incorrect.", code="INVALID_CREDENTIALS")
        return self._response(user)

    def resolve_token(self, token: str) -> User | None:
        return self._repository.get_user_by_token_hash(_token_hash(token))
