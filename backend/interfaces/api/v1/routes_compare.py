"""Comparison routes: run N models on one video, read the report."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from backend.application.ports import (
    ComparisonReportRepositoryPort,
    EnhancementRunRepositoryPort,
    JobQueuePort,
    JobRepositoryPort,
    VideoRepositoryPort,
)
from backend.application.use_cases.compare_models import CompareModels
from backend.application.use_cases.enqueue_job import EnqueueJob
from backend.domain.entities import User
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import ModelName, VideoId
from backend.interfaces.deps import (
    get_comparison_report_repo,
    get_current_user,
    get_enhancement_run_repo,
    get_job_queue,
    get_job_repo,
    get_video_repo,
)
from backend.interfaces.schemas.compare import (
    CompareRequest,
    ComparisonReportResponse,
    ModelMetricsResponse,
)

router = APIRouter(prefix="/compare", tags=["compare"])

CurrentUser = Annotated[User, Depends(get_current_user)]
VideoRepo = Annotated[VideoRepositoryPort, Depends(get_video_repo)]
JobRepo = Annotated[JobRepositoryPort, Depends(get_job_repo)]
JobQueueDep = Annotated[JobQueuePort, Depends(get_job_queue)]
ReportRepo = Annotated[ComparisonReportRepositoryPort, Depends(get_comparison_report_repo)]
RunRepo = Annotated[EnhancementRunRepositoryPort, Depends(get_enhancement_run_repo)]


def get_compare_models(
    video_repo: VideoRepo,
    job_repo: JobRepo,
    report_repo: ReportRepo,
    job_queue: JobQueueDep,
) -> CompareModels:
    enqueue_job = EnqueueJob(job_repo=job_repo, video_repo=video_repo, job_queue=job_queue)
    return CompareModels(video_repo=video_repo, report_repo=report_repo, enqueue_job=enqueue_job)


CompareModelsDep = Annotated[CompareModels, Depends(get_compare_models)]


@router.post(
    "",
    response_model=ComparisonReportResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Run several models on the same video",
)
async def create_comparison(
    payload: CompareRequest, current_user: CurrentUser, use_case: CompareModelsDep
) -> ComparisonReportResponse:
    report = await use_case.execute(
        VideoId(payload.video_id),
        [ModelName(name) for name in payload.model_names],
        payload.config,
    )
    return ComparisonReportResponse.model_validate(report)


@router.get(
    "/{report_id}", response_model=ComparisonReportResponse, summary="Get a comparison report"
)
async def get_comparison(
    report_id: UUID, current_user: CurrentUser, report_repo: ReportRepo
) -> ComparisonReportResponse:
    report = await report_repo.get_by_id(report_id)
    if report is None:
        raise ResourceNotFoundError(f"Comparison report {report_id} not found")
    return ComparisonReportResponse.model_validate(report)


@router.get(
    "/{report_id}/metrics",
    response_model=list[ModelMetricsResponse],
    summary="Per-model quality and cost for a comparison report",
)
async def get_comparison_metrics(
    report_id: UUID,
    current_user: CurrentUser,
    report_repo: ReportRepo,
    job_repo: JobRepo,
    run_repo: RunRepo,
) -> list[ModelMetricsResponse]:
    report = await report_repo.get_by_id(report_id)
    if report is None:
        raise ResourceNotFoundError(f"Comparison report {report_id} not found")

    results: list[ModelMetricsResponse] = []
    for job_id in report.job_ids:
        job = await job_repo.get_by_id(job_id)
        if job is None:
            continue
        run = await run_repo.get_by_job(job_id)
        results.append(
            ModelMetricsResponse(
                model_name=str(job.model_name),
                job_id=job.id,
                status=job.status,
                psnr=run.psnr if run is not None else None,
                ssim=run.ssim if run is not None else None,
                vram_peak_mb=job.vram_peak_mb,
                latency_seconds=job.latency_seconds,
            )
        )
    return results
