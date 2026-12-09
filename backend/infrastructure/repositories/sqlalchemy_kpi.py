"""KPI aggregates over videos/jobs/enhancement_runs."""

from __future__ import annotations

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, sessionmaker

from backend.application.ports import KpiSnapshot
from backend.domain.value_objects import JobStatus, VideoStatus
from backend.infrastructure.repositories.sqlalchemy_enhancement_run import EnhancementRunModel
from backend.infrastructure.repositories.sqlalchemy_job import JobModel
from backend.infrastructure.repositories.sqlalchemy_video import VideoModel


class SqlAlchemyKpiRepository:
    """Implements KpiRepositoryPort."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def snapshot(self) -> KpiSnapshot:
        with self._session_factory() as session:
            videos_total = int(
                session.scalar(
                    select(func.count())
                    .select_from(VideoModel)
                    .where(VideoModel.status != VideoStatus.DELETED.value)
                )
                or 0
            )
            jobs_completed = int(
                session.scalar(
                    select(func.count())
                    .select_from(JobModel)
                    .where(JobModel.status == JobStatus.COMPLETED.value)
                )
                or 0
            )
            avg_latency = session.scalar(
                select(func.avg(JobModel.latency_seconds)).where(
                    JobModel.latency_seconds.is_not(None)
                )
            )
            avg_psnr = session.scalar(
                select(func.avg(EnhancementRunModel.psnr)).where(
                    EnhancementRunModel.psnr.is_not(None)
                )
            )
            top_model_row = session.execute(
                select(JobModel.model_name, func.avg(EnhancementRunModel.psnr).label("avg_psnr"))
                .join(EnhancementRunModel, EnhancementRunModel.job_id == JobModel.id)
                .group_by(JobModel.model_name)
                .order_by(desc("avg_psnr"))
                .limit(1)
            ).first()

        return KpiSnapshot(
            videos_total=videos_total,
            jobs_completed=jobs_completed,
            avg_latency_seconds=float(avg_latency or 0.0),
            avg_psnr=float(avg_psnr or 0.0),
            top_model_by_psnr=str(top_model_row[0]) if top_model_row is not None else None,
        )
