"""Job repository with unique-triple idempotency and optimistic locking (version_id_col)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.orm.exc import StaleDataError

from backend.domain.entities import Job
from backend.domain.exceptions import (
    ConcurrencyConflictError,
    DuplicateResourceError,
    ResourceNotFoundError,
)
from backend.domain.value_objects import JobId, JobStatus, ModelName, VideoId
from backend.infrastructure.database import Base, JSONType, as_utc


class JobModel(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint(
            "video_id", "model_name", "config_hash", name="uq_jobs_video_model_config"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    video_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("videos.id"), index=True, nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(32), nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=JobStatus.QUEUED.value, index=True
    )
    progress: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    enqueued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    output_video_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("videos.id"), nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    vram_peak_mb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __mapper_args__ = {"version_id_col": version}


def _to_domain(model: JobModel) -> Job:
    return Job(
        id=JobId(model.id),
        video_id=VideoId(model.video_id),
        model_name=ModelName(model.model_name),
        config_json=dict(model.config_json or {}),
        config_hash=model.config_hash,
        status=JobStatus(model.status),
        progress=model.progress,
        enqueued_at=as_utc(model.enqueued_at),
        started_at=as_utc(model.started_at) if model.started_at else None,
        completed_at=as_utc(model.completed_at) if model.completed_at else None,
        output_video_id=VideoId(model.output_video_id) if model.output_video_id else None,
        error_message=model.error_message,
        vram_peak_mb=model.vram_peak_mb,
        latency_seconds=model.latency_seconds,
        version=model.version,
    )


def _apply(model: JobModel, job: Job) -> None:
    model.video_id = job.video_id
    model.model_name = job.model_name
    model.config_json = job.config_json
    model.config_hash = job.config_hash
    model.status = job.status.value
    model.progress = job.progress
    model.started_at = job.started_at
    model.completed_at = job.completed_at
    model.output_video_id = job.output_video_id
    model.error_message = job.error_message
    model.vram_peak_mb = job.vram_peak_mb
    model.latency_seconds = job.latency_seconds


class SqlAlchemyJobRepository:
    """Implements JobRepositoryPort."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def add(self, job: Job) -> Job:
        with self._session_factory() as session:
            model = JobModel(
                id=job.id,
                video_id=job.video_id,
                model_name=job.model_name,
                config_json=job.config_json,
                config_hash=job.config_hash,
                status=job.status.value,
                progress=job.progress,
                enqueued_at=job.enqueued_at,
                started_at=job.started_at,
                completed_at=job.completed_at,
                output_video_id=job.output_video_id,
                error_message=job.error_message,
                vram_peak_mb=job.vram_peak_mb,
                latency_seconds=job.latency_seconds,
            )
            session.add(model)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise DuplicateResourceError(
                    "A job with the same (video_id, model_name, config_hash) already exists"
                ) from exc
            session.refresh(model)
            return _to_domain(model)

    async def get_by_id(self, job_id: JobId) -> Job | None:
        with self._session_factory() as session:
            model = session.get(JobModel, job_id)
            return _to_domain(model) if model is not None else None

    async def get_by_triple(
        self, video_id: VideoId, model_name: ModelName, config_hash: str
    ) -> Job | None:
        statement = select(JobModel).where(
            JobModel.video_id == video_id,
            JobModel.model_name == model_name,
            JobModel.config_hash == config_hash,
        )
        with self._session_factory() as session:
            model = session.scalar(statement)
            return _to_domain(model) if model is not None else None

    async def list_by_video(self, video_id: VideoId) -> list[Job]:
        statement = (
            select(JobModel)
            .where(JobModel.video_id == video_id)
            .order_by(JobModel.enqueued_at.desc())
        )
        with self._session_factory() as session:
            return [_to_domain(model) for model in session.scalars(statement)]

    async def update(self, job: Job) -> Job:
        with self._session_factory() as session:
            model = session.get(JobModel, job.id)
            if model is None:
                raise ResourceNotFoundError(f"Job {job.id} not found")
            if model.version != job.version:
                raise ConcurrencyConflictError(
                    f"Job {job.id} was modified: expected version {job.version}, "
                    f"found {model.version}"
                )
            _apply(model, job)
            try:
                session.commit()
            except StaleDataError as exc:
                session.rollback()
                raise ConcurrencyConflictError(
                    f"Job {job.id} was modified by another operation"
                ) from exc
            session.refresh(model)
            return _to_domain(model)
