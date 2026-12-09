"""Celery application factory + JobQueuePort adapter (Redis broker/backend)."""

from __future__ import annotations

from celery import Celery

from backend.core.config import Settings
from backend.domain.value_objects import JobId

ENHANCEMENT_TASK_NAME = "backend.tasks.run_enhancement"
GPU_QUEUE = "gpu"


def create_celery_app(settings: Settings) -> Celery:
    app = Celery("vsr", broker=settings.celery_broker_url, backend=settings.celery_result_backend)
    app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_soft_time_limit=settings.celery_task_soft_time_limit_seconds,
        task_time_limit=settings.celery_task_time_limit_seconds,
        task_track_started=True,
        broker_connection_retry_on_startup=True,
        task_default_queue="default",
    )
    return app


class CeleryJobQueue:
    """Implements JobQueuePort by sending the enhancement task to the gpu queue."""

    def __init__(self, celery_app: Celery) -> None:
        self._celery_app = celery_app

    def enqueue_enhancement(self, job_id: JobId) -> None:
        self._celery_app.send_task(ENHANCEMENT_TASK_NAME, args=[str(job_id)], queue=GPU_QUEUE)
