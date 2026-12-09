"""Use case: run N models on the same source video and persist a comparison report."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from backend.application.ports import ComparisonReportRepositoryPort, VideoRepositoryPort
from backend.application.use_cases.enqueue_job import EnqueueJob
from backend.domain.entities import ComparisonReport
from backend.domain.exceptions import ResourceNotFoundError, ValidationError
from backend.domain.value_objects import ModelName, VideoId, VideoStatus


@dataclass
class CompareModels:
    video_repo: VideoRepositoryPort
    report_repo: ComparisonReportRepositoryPort
    enqueue_job: EnqueueJob

    async def execute(
        self, video_id: VideoId, model_names: list[ModelName], config: dict[str, Any]
    ) -> ComparisonReport:
        video = await self.video_repo.get_by_id(video_id)
        if video is None or video.status is VideoStatus.DELETED:
            raise ResourceNotFoundError(f"Video {video_id} not found")

        unique_models = list(dict.fromkeys(model_names))
        if not unique_models:
            raise ValidationError("At least one model is required")

        jobs = [
            await self.enqueue_job.execute(video_id, model_name, config)
            for model_name in unique_models
        ]
        report = ComparisonReport(
            id=uuid4(),
            source_video_id=video_id,
            job_ids=[job.id for job in jobs],
            created_at=datetime.now(UTC),
        )
        return await self.report_repo.add(report)
