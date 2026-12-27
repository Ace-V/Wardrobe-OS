"""Run the durable local AI worker with: python -m app.jobs.worker"""

from __future__ import annotations

import asyncio
import logging

from app.ai.ollama_provider import OllamaProvider
from app.core.config import get_settings
from app.core.storage import StorageConfig
from app.database.session import create_db_engine, create_session_factory
from app.jobs.handlers import execute_job
from app.jobs.repository import AIJobRepository
from app.repositories.clothing_repository import ClothingRepository
from app.repositories.image_repository import ImageRepository
from app.repositories.taxonomy_repository import TaxonomyRepository

logger = logging.getLogger(__name__)


async def run_worker() -> None:
    settings = get_settings()
    if not settings.ai_enabled or settings.ai_provider == "disabled":
        logger.info("AI is disabled; worker will not start.")
        return
    storage = StorageConfig.from_settings(settings)
    storage.ensure_directories()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    provider = OllamaProvider(settings)
    try:
        while True:
            db = session_factory()
            try:
                job_repo = AIJobRepository(db)
                job = job_repo.claim_next()
                if job is None:
                    await asyncio.sleep(settings.ai_worker_poll_seconds)
                    continue
                try:
                    await execute_job(
                        job,
                        provider=provider,
                        storage=storage,
                        clothing_repo=ClothingRepository(db),
                        image_repo=ImageRepository(db),
                        taxonomy_repo=TaxonomyRepository(db),
                        job_repo=job_repo,
                        api_v1_prefix=settings.api_v1_prefix,
                    )
                except Exception as exc:
                    logger.exception("AI job %s failed", job.id)
                    job_repo.fail_or_retry(job, str(exc))
            finally:
                db.close()
    finally:
        engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker())
