"""Job routes: enqueue (idempotent), read, and the SSE progress stream."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import StreamingResponse

from backend.application.ports import (
    JobQueuePort,
    JobRepositoryPort,
    ProgressBusPort,
    ProgressEvent,
    VideoRepositoryPort,
)
from backend.application.use_cases.enqueue_job import EnqueueJob
from backend.domain.entities import User
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import (
    TERMINAL_JOB_STATUSES,
    JobId,
    ModelName,
    VideoId,
)
from backend.interfaces.deps import (
    get_current_user,
    get_job_queue,
    get_job_repo,
    get_progress_bus,
    get_video_repo,
)
from backend.interfaces.rate_limit import limiter, run_job_rate_limit, user_or_ip_key
from backend.interfaces.schemas.jobs import JobCreateRequest, JobResponse

router = APIRouter(tags=["jobs"])

CurrentUser = Annotated[User, Depends(get_current_user)]
JobRepo = Annotated[JobRepositoryPort, Depends(get_job_repo)]
VideoRepo = Annotated[VideoRepositoryPort, Depends(get_video_repo)]
JobQueueDep = Annotated[JobQueuePort, Depends(get_job_queue)]
ProgressBusDep = Annotated[ProgressBusPort, Depends(get_progress_bus)]


def get_enqueue_job(job_repo: JobRepo, video_repo: VideoRepo, job_queue: JobQueueDep) -> EnqueueJob:
    return EnqueueJob(job_repo=job_repo, video_repo=video_repo, job_queue=job_queue)


EnqueueJobDep = Annotated[EnqueueJob, Depends(get_enqueue_job)]


def _format_sse(event: ProgressEvent) -> str:
    if event.event == "heartbeat":
        return ": keep-alive\n\n"
    return f"event: {event.event}\ndata: {json.dumps(asdict(event))}\n\n"


@router.post(
    "/jobs",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Enqueue an enhancement job (idempotent on video/model/config)",
)
@limiter.limit(run_job_rate_limit, key_func=user_or_ip_key)
async def create_job(
    request: Request,
    current_user: CurrentUser,
    payload: JobCreateRequest,
    use_case: EnqueueJobDep,
) -> JobResponse:
    job = await use_case.execute(
        VideoId(payload.video_id), ModelName(payload.model_name), payload.config
    )
    return JobResponse.model_validate(job)


@router.get("/jobs", response_model=list[JobResponse], summary="List jobs for a video")
async def list_jobs(
    video_id: Annotated[UUID, Query()], current_user: CurrentUser, job_repo: JobRepo
) -> list[JobResponse]:
    jobs = await job_repo.list_by_video(VideoId(video_id))
    return [JobResponse.model_validate(job) for job in jobs]


@router.get("/jobs/{job_id}", response_model=JobResponse, summary="Get a job")
async def get_job(job_id: UUID, job_repo: JobRepo) -> JobResponse:
    job = await job_repo.get_by_id(JobId(job_id))
    if job is None:
        raise ResourceNotFoundError(f"Job {job_id} not found")
    return JobResponse.model_validate(job)


@router.get(
    "/stream/jobs/{job_id}",
    summary="SSE stream of job progress (text/event-stream)",
    response_class=StreamingResponse,
)
async def stream_job(
    job_id: UUID, job_repo: JobRepo, progress_bus: ProgressBusDep
) -> StreamingResponse:
    typed_job_id = JobId(job_id)

    async def event_stream() -> AsyncIterator[str]:
        job = await job_repo.get_by_id(typed_job_id)
        if job is None:
            yield _format_sse(
                ProgressEvent(event="error", job_id=str(typed_job_id), message="Job not found")
            )
            return
        # Snapshot first: pub/sub has no replay, so a late subscriber still sees state.
        yield _format_sse(
            ProgressEvent(
                event="status",
                job_id=str(typed_job_id),
                status=job.status.value,
                progress=job.progress,
            )
        )
        if job.status in TERMINAL_JOB_STATUSES:
            yield _format_sse(
                ProgressEvent(
                    event="done",
                    job_id=str(typed_job_id),
                    status=job.status.value,
                    progress=job.progress,
                    vram_peak_mb=job.vram_peak_mb,
                )
            )
            return
        async for event in progress_bus.subscribe(typed_job_id):
            yield _format_sse(event)
            if event.event in {"done", "error"}:
                return

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
