"""EnhancementRun repository (one run per job)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Integer, Uuid, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from backend.domain.entities import EnhancementRun
from backend.domain.exceptions import DuplicateResourceError
from backend.domain.value_objects import JobId
from backend.infrastructure.database import Base, as_utc


class EnhancementRunModel(Base):
    __tablename__ = "enhancement_runs"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("jobs.id"), unique=True, nullable=False
    )
    input_width: Mapped[int] = mapped_column(Integer, nullable=False)
    input_height: Mapped[int] = mapped_column(Integer, nullable=False)
    output_width: Mapped[int] = mapped_column(Integer, nullable=False)
    output_height: Mapped[int] = mapped_column(Integer, nullable=False)
    psnr: Mapped[float | None] = mapped_column(Float, nullable=True)
    ssim: Mapped[float | None] = mapped_column(Float, nullable=True)
    frames_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


def _to_domain(model: EnhancementRunModel) -> EnhancementRun:
    return EnhancementRun(
        id=model.id,
        job_id=JobId(model.job_id),
        input_width=model.input_width,
        input_height=model.input_height,
        output_width=model.output_width,
        output_height=model.output_height,
        frames_processed=model.frames_processed,
        started_at=as_utc(model.started_at),
        finished_at=as_utc(model.finished_at),
        psnr=model.psnr,
        ssim=model.ssim,
    )


class SqlAlchemyEnhancementRunRepository:
    """Implements EnhancementRunRepositoryPort."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def add(self, run: EnhancementRun) -> EnhancementRun:
        with self._session_factory() as session:
            model = EnhancementRunModel(
                id=run.id,
                job_id=run.job_id,
                input_width=run.input_width,
                input_height=run.input_height,
                output_width=run.output_width,
                output_height=run.output_height,
                psnr=run.psnr,
                ssim=run.ssim,
                frames_processed=run.frames_processed,
                started_at=run.started_at,
                finished_at=run.finished_at,
            )
            session.add(model)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise DuplicateResourceError(
                    f"An enhancement run for job {run.job_id} already exists"
                ) from exc
            session.refresh(model)
            return _to_domain(model)

    async def get_by_job(self, job_id: JobId) -> EnhancementRun | None:
        with self._session_factory() as session:
            model = session.scalar(
                select(EnhancementRunModel).where(EnhancementRunModel.job_id == job_id)
            )
            return _to_domain(model) if model is not None else None
