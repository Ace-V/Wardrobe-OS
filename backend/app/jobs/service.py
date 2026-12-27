"""Small application service for creating and reading AI jobs."""

from __future__ import annotations

from datetime import UTC

from app.core.config import Settings
from app.core.exceptions import ConflictError, NotFoundError
from app.jobs.repository import AIJobRepository
from app.models.ai_job import AIJob


def job_to_dict(job: AIJob) -> dict:
    return {
        "id": job.id,
        "job_type": job.job_type,
        "status": job.status,
        "attempts": job.attempts,
        "error_message": job.error_message,
        "result": job.result_data,
        "created_at": job.created_at.astimezone(UTC).isoformat(),
        "completed_at": job.completed_at.astimezone(UTC).isoformat()
        if job.completed_at
        else None,
    }


class AIJobService:
    def __init__(self, repository: AIJobRepository, settings: Settings) -> None:
        self._repository = repository
        self._settings = settings

    def create(self, *, job_type: str, input_data: dict) -> AIJob:
        if not self._settings.ai_enabled or self._settings.ai_provider == "disabled":
            raise ConflictError("AI is disabled in the current environment.", code="AI_DISABLED")
        return self._repository.create(
            job_type=job_type,
            input_data=input_data,
            max_attempts=self._settings.ai_worker_max_attempts,
        )

    def get_or_404(self, job_id: str) -> AIJob:
        job = self._repository.get(job_id)
        if job is None:
            raise NotFoundError(f"AI job '{job_id}' was not found.", code="AI_JOB_NOT_FOUND")
        return job

    def cancel(self, job_id: str) -> AIJob:
        job = self.get_or_404(job_id)
        if job.status not in {"queued", "running"}:
            raise ConflictError(
                f"AI job cannot be cancelled from status '{job.status}'.",
                code="AI_JOB_NOT_CANCELLABLE",
            )
        return self._repository.cancel(job)

    def mark_applied(self, job: AIJob, item_id: str) -> AIJob:
        job.result_data = {**(job.result_data or {}), "applied_item_id": item_id}
        return self._repository.save(job)
