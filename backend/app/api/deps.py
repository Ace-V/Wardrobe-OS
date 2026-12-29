"""Shared FastAPI dependency injection providers."""

from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.ai.ollama_provider import OllamaProvider
from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.core.storage import StorageConfig
from app.database.session import session_generator
from app.jobs.repository import AIJobRepository
from app.jobs.service import AIJobService
from app.models.user import User
from app.repositories.auth_repository import AuthRepository
from app.repositories.clothing_repository import ClothingRepository
from app.repositories.dashboard_repository import DashboardRepository
from app.repositories.health_repository import HealthRepository
from app.repositories.image_repository import ImageRepository
from app.repositories.taxonomy_repository import TaxonomyRepository
from app.services.auth_service import AuthService
from app.services.clothing_service import ClothingService
from app.services.dashboard_service import DashboardService
from app.services.health_service import HealthService
from app.services.image_service import ImageService
from app.services.taxonomy_service import TaxonomyService
from app.workflows.analyze_clothing import ClothingAnalysisWorkflow


def get_app_settings(request: Request) -> Settings:
    """Return Settings attached to the FastAPI application state."""
    return request.app.state.settings


def get_storage_config(request: Request) -> StorageConfig:
    """Return resolved StorageConfig attached to the FastAPI application state."""
    return request.app.state.storage


def get_db(request: Request) -> Generator[Session, None, None]:
    """Provide a request-scoped SQLAlchemy session."""
    yield from session_generator(request.app.state.session_factory)


def get_auth_service(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> AuthService:
    return AuthService(AuthRepository(db), settings)


def get_current_user(
    settings: Annotated[Settings, Depends(get_app_settings)],
    db: Annotated[Session, Depends(get_db)],
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(HTTPBearer(auto_error=False)),
    ],
) -> User | None:
    if credentials is None:
        if settings.auth_required:
            raise UnauthorizedError()
        return None
    user = AuthService(AuthRepository(db), settings).resolve_token(credentials.credentials)
    if user is None:
        raise UnauthorizedError("The access token is invalid or expired.", code="INVALID_TOKEN")
    return user


def get_owner_key(user: Annotated[User | None, Depends(get_current_user)]) -> str | None:
    """Return an account scope, or None for the unscoped local development profile."""
    return user.id if user is not None else None


def get_health_service(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> HealthService:
    return HealthService(repository=HealthRepository(db=db), settings=settings)


def get_taxonomy_service(
    db: Annotated[Session, Depends(get_db)],
) -> TaxonomyService:
    return TaxonomyService(repository=TaxonomyRepository(db=db))


def get_image_service(
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[StorageConfig, Depends(get_storage_config)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ImageService:
    return ImageService(
        image_repo=ImageRepository(db=db),
        clothing_repo=ClothingRepository(db=db),
        storage=storage,
        api_v1_prefix=settings.api_v1_prefix,
    )


def get_clothing_service(
    db: Annotated[Session, Depends(get_db)],
    image_service: Annotated[ImageService, Depends(get_image_service)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ClothingService:
    return ClothingService(
        clothing_repo=ClothingRepository(db=db),
        taxonomy_repo=TaxonomyRepository(db=db),
        image_service=image_service,
        api_v1_prefix=settings.api_v1_prefix,
    )


def get_dashboard_service(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> DashboardService:
    return DashboardService(
        repository=DashboardRepository(db=db),
        api_v1_prefix=settings.api_v1_prefix,
    )


def get_ai_job_service(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> AIJobService:
    return AIJobService(repository=AIJobRepository(db), settings=settings)


def get_clothing_analysis_workflow(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    storage: Annotated[StorageConfig, Depends(get_storage_config)],
) -> ClothingAnalysisWorkflow:
    image_service = ImageService(
        image_repo=ImageRepository(db=db),
        clothing_repo=ClothingRepository(db=db),
        storage=storage,
        api_v1_prefix=settings.api_v1_prefix,
    )
    return ClothingAnalysisWorkflow(
        provider=OllamaProvider(settings),
        storage=storage,
        taxonomy=TaxonomyRepository(db=db),
        clothing=ClothingService(
            clothing_repo=ClothingRepository(db=db),
            taxonomy_repo=TaxonomyRepository(db=db),
            image_service=image_service,
            api_v1_prefix=settings.api_v1_prefix,
        ),
        images=image_service,
    )
