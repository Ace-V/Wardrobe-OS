"""Job handlers. This is the bridge between the generic queue and workflows."""

from __future__ import annotations

from app.ai.provider import AIProvider
from app.core.storage import StorageConfig
from app.jobs.repository import AIJobRepository
from app.models.ai_job import AIJob
from app.repositories.clothing_repository import ClothingRepository
from app.repositories.image_repository import ImageRepository
from app.repositories.taxonomy_repository import TaxonomyRepository
from app.services.clothing_service import ClothingService
from app.services.image_service import ImageService
from app.workflows.analyze_clothing import ClothingAnalysisWorkflow
from app.workflows.suggest_outfits import OutfitSuggestionWorkflow


async def execute_job(
    job: AIJob,
    *,
    provider: AIProvider,
    storage: StorageConfig,
    clothing_repo: ClothingRepository,
    image_repo: ImageRepository,
    taxonomy_repo: TaxonomyRepository,
    job_repo: AIJobRepository,
    api_v1_prefix: str,
) -> None:
    if job.job_type == "outfit_suggestion":
        from app.ai.schemas import OutfitSuggestionRequest, OutfitSuggestionResult

        request = OutfitSuggestionRequest.model_validate(job.input_data["request"])
        suggestions = await OutfitSuggestionWorkflow(provider).run(
            catalog=job.input_data["catalog"], request=request
        )
        result = OutfitSuggestionResult(request=request, suggestions=suggestions)
        job_repo.succeed(job, result.model_dump(mode="json"))
        return
    if job.job_type != "clothing_analysis":
        raise ValueError(f"Unsupported AI job type '{job.job_type}'.")

    images = ImageService(
        image_repo=image_repo,
        clothing_repo=clothing_repo,
        storage=storage,
        api_v1_prefix=api_v1_prefix,
    )
    clothing = ClothingService(
        clothing_repo=clothing_repo,
        taxonomy_repo=taxonomy_repo,
        image_service=images,
        api_v1_prefix=api_v1_prefix,
    )
    workflow = ClothingAnalysisWorkflow(
        provider=provider,
        storage=storage,
        taxonomy=taxonomy_repo,
        clothing=clothing,
        images=images,
    )
    source_path = storage.tmp_dir / str(job.input_data["source_filename"])
    analysis = await workflow.analyze(source_path)
    job_repo.succeed(job, analysis.model_dump(mode="json"))
