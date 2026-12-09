"""ComparisonReport repository (LLM summary metadata + compared job ids as JSON)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Float, ForeignKey, String, Uuid, select
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from backend.domain.entities import ComparisonReport
from backend.domain.value_objects import JobId, VideoId
from backend.infrastructure.database import Base, JSONType, as_utc


class ComparisonReportModel(Base):
    __tablename__ = "comparison_reports"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_video_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("videos.id"), index=True, nullable=False
    )
    job_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    summary_text: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    llm_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC), index=True
    )


def _to_domain(model: ComparisonReportModel) -> ComparisonReport:
    return ComparisonReport(
        id=model.id,
        source_video_id=VideoId(model.source_video_id),
        job_ids=[JobId(UUID(job_id)) for job_id in (model.job_ids or [])],
        created_at=as_utc(model.created_at),
        summary_text=model.summary_text,
        prompt_version=model.prompt_version,
        llm_model=model.llm_model,
        temperature=model.temperature,
    )


class SqlAlchemyComparisonReportRepository:
    """Implements ComparisonReportRepositoryPort."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def add(self, report: ComparisonReport) -> ComparisonReport:
        with self._session_factory() as session:
            model = ComparisonReportModel(
                id=report.id,
                source_video_id=report.source_video_id,
                job_ids=[str(job_id) for job_id in report.job_ids],
                summary_text=report.summary_text,
                prompt_version=report.prompt_version,
                llm_model=report.llm_model,
                temperature=report.temperature,
                created_at=report.created_at,
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return _to_domain(model)

    async def get_by_id(self, report_id: UUID) -> ComparisonReport | None:
        with self._session_factory() as session:
            model = session.get(ComparisonReportModel, report_id)
            return _to_domain(model) if model is not None else None

    async def list_recent(self, limit: int = 20) -> list[ComparisonReport]:
        statement = (
            select(ComparisonReportModel)
            .order_by(ComparisonReportModel.created_at.desc())
            .limit(limit)
        )
        with self._session_factory() as session:
            return [_to_domain(model) for model in session.scalars(statement)]
