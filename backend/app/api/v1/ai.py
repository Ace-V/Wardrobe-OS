"""AI job endpoints for photo analysis and human-approved application."""

from __future__ import annotations

import json
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.ai.schemas import (
    AIJobResponse,
    ApplyClothingAnalysisResponse,
    ClothingAnalysis,
    OutfitSuggestionRequest,
)
from app.api.deps import (
    get_ai_job_service,
    get_clothing_analysis_workflow,
    get_db,
    get_owner_key,
    get_storage_config,
)
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    PayloadTooLargeError,
)
from app.core.storage import StorageConfig
from app.jobs.service import AIJobService, job_to_dict
from app.models.ai_job import AIJob
from app.repositories.clothing_repository import ClothingRepository
from app.workflows.analyze_clothing import ClothingAnalysisWorkflow
from app.workflows.suggest_outfits import build_wardrobe_catalog

router = APIRouter(prefix="/ai", tags=["ai"])


def _response(job: AIJob) -> AIJobResponse:
    return AIJobResponse.model_validate(job_to_dict(job))


@router.post(
    "/clothing-analysis",
    response_model=AIJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue AI analysis for a clothing photo",
)
async def create_clothing_analysis_job(
    service: Annotated[AIJobService, Depends(get_ai_job_service)],
    storage: Annotated[StorageConfig, Depends(get_storage_config)],
    file: Annotated[UploadFile, File(description="JPEG, PNG, or WebP clothing photo")],
    original_filename: Annotated[str | None, Form()] = None,
    owner_key: Annotated[str | None, Depends(get_owner_key)] = None,
) -> AIJobResponse:
    allowed = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
    if file.content_type and file.content_type.lower() not in allowed:
        raise BadRequestError(
            "Only JPEG, PNG, and WebP photos are supported.", code="AI_INVALID_IMAGE"
        )

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > storage.max_upload_bytes:
            raise PayloadTooLargeError("AI source photo is too large.", code="AI_IMAGE_TOO_LARGE")
        chunks.append(chunk)
    raw = b"".join(chunks)
    if not raw:
        raise BadRequestError("The AI source photo is empty.", code="AI_EMPTY_IMAGE")

    storage.ensure_directories()
    source_filename = f"ai-source-{uuid.uuid4().hex}.bin"
    source_path = storage.tmp_dir / source_filename
    source_path.write_bytes(raw)
    try:
        job = service.create(
            job_type="clothing_analysis",
            input_data={
                "source_filename": source_filename,
                "original_filename": original_filename or file.filename or "wardrobe-photo.jpg",
                "content_type": file.content_type or "image/jpeg",
            },
            owner_key=owner_key,
        )
    except Exception:
        source_path.unlink(missing_ok=True)
        raise
    return _response(job)


@router.post(
    "/outfit-suggestions",
    response_model=AIJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue AI outfit suggestions from the current wardrobe",
)
def create_outfit_suggestion_job(
    payload: OutfitSuggestionRequest,
    service: Annotated[AIJobService, Depends(get_ai_job_service)],
    db: Annotated[Session, Depends(get_db)],
    owner_key: Annotated[str | None, Depends(get_owner_key)],
) -> AIJobResponse:
    items = ClothingRepository(db).list_all_available()
    catalog = build_wardrobe_catalog(items)
    if len(catalog) < 2:
        raise ConflictError(
            "At least two available wardrobe items are required.", code="AI_WARDROBE_TOO_SMALL"
        )
    job = service.create(
        job_type="outfit_suggestion",
        input_data={"request": payload.model_dump(mode="json"), "catalog": catalog},
        owner_key=owner_key,
    )
    return _response(job)


@router.get("/jobs/{job_id}", response_model=AIJobResponse, summary="Get an AI job status")
def get_ai_job(
    job_id: str,
    service: Annotated[AIJobService, Depends(get_ai_job_service)],
    owner_key: Annotated[str | None, Depends(get_owner_key)],
) -> AIJobResponse:
    return _response(service.get_or_404(job_id, owner_key=owner_key))


@router.post("/jobs/{job_id}/cancel", response_model=AIJobResponse, summary="Cancel an AI job")
def cancel_ai_job(
    job_id: str,
    service: Annotated[AIJobService, Depends(get_ai_job_service)],
    owner_key: Annotated[str | None, Depends(get_owner_key)],
) -> AIJobResponse:
    return _response(service.cancel(job_id, owner_key=owner_key))


@router.post(
    "/clothing-analysis/{job_id}/apply",
    response_model=ApplyClothingAnalysisResponse,
    summary="Apply a reviewed clothing analysis to the wardrobe",
)
async def apply_clothing_analysis(
    job_id: str,
    service: Annotated[AIJobService, Depends(get_ai_job_service)],
    workflow: Annotated[ClothingAnalysisWorkflow, Depends(get_clothing_analysis_workflow)],
    overrides_json: Annotated[str | None, Form()] = None,
    owner_key: Annotated[str | None, Depends(get_owner_key)] = None,
) -> ApplyClothingAnalysisResponse:
    job = service.get_or_404(job_id, owner_key=owner_key)
    if job.job_type != "clothing_analysis":
        raise ConflictError("This job is not a clothing analysis job.", code="AI_JOB_TYPE_MISMATCH")
    if job.status != "succeeded" or not job.result_data:
        raise ConflictError(
            "The AI job must succeed before it can be applied.", code="AI_JOB_NOT_READY"
        )
    try:
        overrides = json.loads(overrides_json) if overrides_json else {}
    except json.JSONDecodeError as exc:
        raise BadRequestError(
            "overrides_json must be valid JSON.", code="AI_INVALID_OVERRIDES"
        ) from exc
    if not isinstance(overrides, dict):
        raise BadRequestError(
            "overrides_json must contain a JSON object.", code="AI_INVALID_OVERRIDES"
        )

    existing_item_id = job.result_data.get("applied_item_id")
    if existing_item_id:
        existing_item = None
        try:
            loaded = workflow._clothing.get_item(str(existing_item_id))
            existing_item = loaded.model_dump(mode="json")
        except NotFoundError:
            existing_item = None
        return ApplyClothingAnalysisResponse(
            item_id=str(existing_item_id),
            already_applied=True,
            item=existing_item,
        )

    analysis = ClothingAnalysis.model_validate(job.result_data)
    item = await workflow.apply(job=job, analysis=analysis, overrides=overrides)
    service.mark_applied(job, item.id)
    return ApplyClothingAnalysisResponse(
        item_id=item.id,
        already_applied=False,
        item=item.model_dump(mode="json"),
    )
