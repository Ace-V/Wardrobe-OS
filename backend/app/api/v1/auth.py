"""Account registration, login, and current-user endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_auth_service, get_current_user
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(
    payload: RegisterRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    return service.register(payload)


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    return service.login(payload)


@router.get("/me", response_model=UserResponse)
def me(user: Annotated[User | None, Depends(get_current_user)]) -> UserResponse:
    if user is None:
        return UserResponse(
            id="local",
            email="local@wardrobeos.local",
            is_active=True,
            created_at=datetime.now(tz=UTC),
        )
    return UserResponse.model_validate(user, from_attributes=True)
