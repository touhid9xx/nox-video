"""Use case: run one enhancement job end-to-end.

Pipeline: extract frames (FFmpeg) -> model inference (tiled, FP16 toggle, VRAM guard)
-> reassemble (FFmpeg H.264) -> persist the enhanced video. MODEL_MODE=mock swaps the
model for a bicubic stand-in so the whole pipeline runs without a GPU or checkpoint.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from backend.application.ports import (
    EnhancementRunRepositoryPort,
    IncomingVideo,
    JobRepositoryPort,
    ModelAdapterPort,
    ModelRegistryPort,
    ProgressBusPort,
    ProgressEvent,
    QualityMetricsPort,
    StoragePort,
    VideoIOPort,
    VideoRepositoryPort,
    VramGuardPort,
)
from backend.core.logging import get_logger
from backend.core.paths import AppPaths
from backend.domain.entities import EnhancementRun, Job, Video
from backend.domain.exceptions import (
    ResourceNotFoundError,
    ValidationError,
    VRAMLimitError,
)
from backend.domain.value_objects import JobId, JobStatus, VideoId, VideoStatus

log = get_logger("vsr.run_enhancement")

_PROGRESS_PUBLISH_EVERY = 10


@dataclass
class RunEnhancement:
    job_repo: JobRepositoryPort
    video_repo: VideoRepositoryPort
    progress_bus: ProgressBusPort
    video_io: VideoIOPort
    model_registry: ModelRegistryPort
    vram_guard: VramGuardPort
    storage: StoragePort
    paths: AppPaths
    model_mode: str
    run_repo: EnhancementRunRepositoryPort
    quality_metrics: QualityMetricsPort

    async def execute(self, job_id: JobId) -> None:
        job = await self.job_repo.get_by_id(job_id)
        if job is None:
            raise ResourceNotFoundError(f"Job {job_id} not found")

        started = time.perf_counter()
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(UTC)
        job = await self.job_repo.update(job)
        await self._publish(job, event="status")

        try:
            adapter = await self.model_registry.get_or_load(job.model_name)
            self.vram_guard.reset_peak()

            source = await self.video_repo.get_by_id(job.video_id)
            if source is None or source.status is VideoStatus.DELETED:
                raise ResourceNotFoundError(f"Video {job.video_id} not found")
            if source.width <= 0 or source.height <= 0:
                raise ValidationError("Video must be probed before running a job")

            frames_dir = self.paths.frames_dir(str(job.id))
            enhanced_dir = self.paths.job_work_dir(str(job.id)) / "enhanced"
            output_path = self.paths.output_path(str(job.id))

            extraction = await self.video_io.extract_frames(Path(source.storage_path), frames_dir)
            processed = await self._enhance(
                job, adapter, frames_dir, enhanced_dir, extraction.frame_count
            )
            await self.video_io.reassemble(
                enhanced_dir,
                output_path,
                fps=source.fps or 24.0,
                audio_source=Path(source.storage_path),
            )

            with output_path.open("rb") as stream:
                stored = await self.storage.store(
                    IncomingVideo(
                        filename=f"{Path(source.filename).stem}_x{adapter.scale}.mp4",
                        content_type="video/mp4",
                        stream=stream,
                    )
                )
            output_video = await self._persist_output_video(
                source, stored.sha256, stored.size_bytes, stored.path, stored.ext, adapter.scale
            )

            quality = self.quality_metrics.compute(
                frames_dir, enhanced_dir, scale=adapter.scale, model_name=job.model_name
            )
            await self.run_repo.add(
                EnhancementRun(
                    id=uuid4(),
                    job_id=job.id,
                    input_width=source.width,
                    input_height=source.height,
                    output_width=output_video.width,
                    output_height=output_video.height,
                    frames_processed=processed,
                    started_at=job.started_at or datetime.now(UTC),
                    finished_at=datetime.now(UTC),
                    psnr=quality.psnr,
                    ssim=quality.ssim,
                )
            )

            job.output_video_id = output_video.id
            job.status = JobStatus.COMPLETED
            job.progress = 1.0
            job.vram_peak_mb = self.vram_guard.peak_mb if self.model_mode == "real" else 0
            job.latency_seconds = round(time.perf_counter() - started, 4)
            job.completed_at = datetime.now(UTC)
            job = await self.job_repo.update(job)
            log.info(
                "job_completed",
                job_id=str(job.id),
                model_name=str(job.model_name),
                model_mode=self.model_mode,
                vram_peak_mb=job.vram_peak_mb,
                latency_seconds=job.latency_seconds,
                frames=processed,
            )
            await self._publish(job, event="done", vram_peak_mb=job.vram_peak_mb)
        except VRAMLimitError as exc:
            # Free VRAM immediately: the next job must not inherit a full card.
            await self.model_registry.unload(job.model_name)
            await self._fail(job, JobStatus.VRAM_LIMIT, str(exc))
            raise
        except Exception as exc:
            await self._fail(job, JobStatus.FAILED, str(exc))
            raise
        finally:
            self.model_registry.mark_used(job.model_name)

    async def _enhance(
        self,
        job: Job,
        adapter: ModelAdapterPort,
        frames_dir: Path,
        enhanced_dir: Path,
        total_frames: int,
    ) -> int:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[tuple[int, int] | None] = asyncio.Queue()

        def on_progress(processed: int, total: int) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, (processed, total))

        consumer = asyncio.create_task(self._consume_progress(job, queue))
        try:
            # The adapter blocks (torch / PIL); run it in a thread so progress can stream.
            processed = await asyncio.to_thread(
                adapter.enhance_frames, frames_dir, enhanced_dir, on_progress
            )
        finally:
            queue.put_nowait(None)
            await consumer
        return processed

    async def _consume_progress(
        self, job: Job, queue: asyncio.Queue[tuple[int, int] | None]
    ) -> None:
        last_published = -1
        while True:
            item = await queue.get()
            if item is None:
                return
            processed, total = item
            self.model_registry.mark_used(job.model_name)
            if processed % _PROGRESS_PUBLISH_EVERY != 0 and processed != total:
                continue
            if processed == last_published:
                continue
            last_published = processed
            progress = processed / total if total else 1.0
            await self._publish(job, event="progress", progress=progress)

    async def _persist_output_video(
        self,
        source: Video,
        sha256: str,
        size_bytes: int,
        path: Path,
        ext: str,
        scale: int,
    ) -> Video:
        existing = await self.video_repo.get_by_sha256(sha256)
        if existing is not None:
            return existing
        now = datetime.now(UTC)
        output = Video(
            id=VideoId(uuid4()),
            owner_id=source.owner_id,
            filename=f"{Path(source.filename).stem}_x{scale}.mp4",
            sha256=sha256,
            size_bytes=size_bytes,
            duration_seconds=source.duration_seconds,
            width=source.width * scale,
            height=source.height * scale,
            fps=source.fps,
            codec="h264",
            ext=ext,
            storage_path=str(path),
            status=VideoStatus.PROBED,
            created_at=now,
            updated_at=now,
        )
        return await self.video_repo.add(output)

    async def _fail(self, job: Job, status: JobStatus, message: str) -> None:
        job.status = status
        job.error_message = message[:2000]
        job.vram_peak_mb = self.vram_guard.peak_mb if self.model_mode == "real" else 0
        job.completed_at = datetime.now(UTC)
        job = await self.job_repo.update(job)
        log.warning(
            "job_failed",
            job_id=str(job.id),
            status=status.value,
            error=message,
            vram_peak_mb=job.vram_peak_mb,
        )
        await self._publish(job, event="error", vram_peak_mb=job.vram_peak_mb)

    async def _publish(
        self,
        job: Job,
        *,
        event: str,
        progress: float | None = None,
        vram_peak_mb: int | None = None,
    ) -> None:
        await self.progress_bus.publish(
            job.id,
            ProgressEvent(
                event=event,
                job_id=str(job.id),
                status=job.status.value,
                progress=job.progress if progress is None else progress,
                vram_peak_mb=vram_peak_mb,
            ),
        )
