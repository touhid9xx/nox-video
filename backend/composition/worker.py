"""Celery worker entrypoint: builds the container and registers the enhancement task.

Local (Windows):
  celery -A backend.composition.worker:celery_app worker --pool=solo --queues=gpu --concurrency=1
Docker (Linux): same command with the default prefork pool.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from celery import Celery
from celery.signals import worker_shutdown

from backend.application.use_cases.run_enhancement import RunEnhancement
from backend.composition.container import Container, build_container
from backend.core.config import Settings
from backend.core.logging import configure_logging, get_logger
from backend.core.paths import build_paths
from backend.domain.value_objects import JobId
from backend.infrastructure.external.celery_queue import (
    ENHANCEMENT_TASK_NAME,
    GPU_QUEUE,
    create_celery_app,
)

settings = Settings()
configure_logging(settings.app_log_level)
log = get_logger("vsr.worker")
container: Container = build_container(settings)
celery_app: Celery = create_celery_app(settings)

if settings.model_mode == "real":
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("GPU worker requires CUDA; set MODEL_MODE=mock for CPU-only development")

container.model_registry.start_idle_monitor()


@celery_app.task(name=ENHANCEMENT_TASK_NAME, queue=GPU_QUEUE)
def run_enhancement_task(job_id: str) -> None:
    """Celery entrypoint for one enhancement job."""
    use_case = RunEnhancement(
        job_repo=container.job_repo,
        video_repo=container.video_repo,
        progress_bus=container.progress_bus,
        video_io=container.video_io,
        model_registry=container.model_registry,
        vram_guard=container.vram_guard,
        storage=container.storage,
        paths=build_paths(settings),
        model_mode=settings.model_mode,
        run_repo=container.run_repo,
        quality_metrics=container.quality_metrics,
    )
    log.info("task_started", job_id=job_id, task=ENHANCEMENT_TASK_NAME)
    asyncio.run(use_case.execute(JobId(UUID(job_id))))
    log.info("task_finished", job_id=job_id)


@worker_shutdown.connect
def _on_worker_shutdown(**_kwargs: object) -> None:
    asyncio.run(container.dispose())
