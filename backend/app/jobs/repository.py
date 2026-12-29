"""Persistence operations for the SQLite-backed AI job queue."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.ai_job import AIJob
from app.models.mixins import generate_uuid


class AIJobRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self,
        *,
        job_type: str,
        input_data: dict,
        max_attempts: int,
        owner_key: str | None = None,
    ) -> AIJob:
        job = AIJob(
            id=generate_uuid(),
            job_type=job_type,
            owner_key=owner_key,
            status="queued",
            input_data=input_data,
            attempts=0,
            max_attempts=max_attempts,
            available_at=datetime.now(tz=UTC),
        )
        self._db.add(job)
        self._db.commit()
        self._db.refresh(job)
        return job

    def get(self, job_id: str, *, owner_key: str | None = None) -> AIJob | None:
        stmt = select(AIJob).where(AIJob.id == job_id)
        if owner_key is not None:
            stmt = stmt.where(AIJob.owner_key == owner_key)
        return self._db.scalar(stmt)

    def count_created_since(self, *, owner_key: str, since) -> int:
        stmt = select(func.count(AIJob.id)).where(
            AIJob.owner_key == owner_key, AIJob.created_at >= since
        )
        return int(self._db.scalar(stmt) or 0)

    def claim_next(self) -> AIJob | None:
        """Claim one ready job. The conditional update prevents double-claiming."""
        now = datetime.now(tz=UTC)
        job = self._db.scalar(
            select(AIJob)
            .where(
                AIJob.status == "queued",
                AIJob.available_at <= now,
            )
            .order_by(AIJob.created_at)
            .limit(1)
        )
        if job is None:
            return None

        claimed = self._db.execute(
            update(AIJob)
            .where(AIJob.id == job.id, AIJob.status == "queued")
            .values(status="running", started_at=now, attempts=AIJob.attempts + 1)
        )
        self._db.commit()
        if claimed.rowcount != 1:
            return None
        return self._db.get(AIJob, job.id)

    def succeed(self, job: AIJob, result_data: dict) -> AIJob:
        job.status = "succeeded"
        job.result_data = result_data
        job.error_message = None
        job.completed_at = datetime.now(tz=UTC)
        self._db.add(job)
        self._db.commit()
        self._db.refresh(job)
        return job

    def fail_or_retry(self, job: AIJob, message: str) -> AIJob:
        now = datetime.now(tz=UTC)
        job.error_message = message[:4000]
        job.started_at = None
        if job.attempts < job.max_attempts:
            delay = min(60, 2 ** job.attempts)
            job.status = "queued"
            job.available_at = now + timedelta(seconds=delay)
        else:
            job.status = "failed"
            job.completed_at = now
        self._db.add(job)
        self._db.commit()
        self._db.refresh(job)
        return job

    def cancel(self, job: AIJob) -> AIJob:
        if job.status in {"queued", "running"}:
            job.status = "cancelled"
            job.completed_at = datetime.now(tz=UTC)
            self._db.add(job)
            self._db.commit()
            self._db.refresh(job)
        return job

    def save(self, job: AIJob) -> AIJob:
        self._db.add(job)
        self._db.commit()
        self._db.refresh(job)
        return job
