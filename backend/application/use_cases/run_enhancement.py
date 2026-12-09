"""Use case: run one enhancement job.

BACKEND-B5 ships the MOCK branch only (no model, vram_peak_mb=0). The real
Real-ESRGAN inference branch is wired in BACKEND-B6 behind the same use case.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, datetime

from backend.application.ports import JobRepositoryPort, ProgressBusPort, ProgressEvent
from backend.core.logging import get_logger
from backend.domain.exceptions import JobFailure, ResourceNotFoundError
from backend.domain.value_objects import JobId, JobStatus

_MOCK_PROGRESS_STEPS = (0.25, 0.5, 0.75, 1.0)


@dataclass
class RunEnhancement:
    job_repo: JobRepositoryPort
    progress_bus: ProgressBusPort
    model_mode: str

    async def execute(self, job_id: JobId) -> None:
        log = get_logger("vsr.run_enhancement")
        job = await self.job_repo.get_by_id(job_id)
        if job is None:
            raise ResourceNotFoundError(f"Job {job_id} not found")

        started = time.perf_counter()
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(UTC)
        job = await self.job_repo.update(job)
        await self._publish(job_id, job.status.value, job.progress)

        if self.model_mode != "mock":
            raise JobFailure("Real model inference is wired in BACKEND-B6")

        for step in _MOCK_PROGRESS_STEPS:
            job.progress = step
            job = await self.job_repo.update(job)
            await self._publish(job_id, job.status.value, job.progress)

        latency = time.perf_counter() - started
        job.status = JobStatus.COMPLETED
        job.progress = 1.0
        job.vram_peak_mb = 0  # mock: no model touched the GPU
        job.latency_seconds = round(latency, 4)
        job.completed_at = datetime.now(UTC)
        job = await self.job_repo.update(job)

        log.info(
            "job_completed",
            job_id=str(job_id),
            model_name=str(job.model_name),
            model_mode="mock",
            vram_peak_mb=0,
            latency_seconds=job.latency_seconds,
        )
        await self._publish(job_id, job.status.value, 1.0, vram_peak_mb=0, event="done")

    async def _publish(
        self,
        job_id: JobId,
        status: str,
        progress: float,
        *,
        vram_peak_mb: int | None = None,
        event: str = "progress",
    ) -> None:
        await self.progress_bus.publish(
            job_id,
            ProgressEvent(
                event=event,
                job_id=str(job_id),
                status=status,
                progress=progress,
                vram_peak_mb=vram_peak_mb,
            ),
        )
