"""AuditLog repository (append-only)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, Uuid, select
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from backend.domain.entities import AuditLog
from backend.infrastructure.database import Base, JSONType, as_utc


class AuditLogModel(Base):
    __tablename__ = "audit_logs"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC), index=True
    )


def _to_domain(model: AuditLogModel) -> AuditLog:
    return AuditLog(
        id=model.id,
        actor=model.actor,
        action=model.action,
        entity=model.entity,
        entity_id=model.entity_id,
        request_id=model.request_id,
        timestamp=as_utc(model.timestamp),
        before=dict(model.before) if model.before is not None else None,
        after=dict(model.after) if model.after is not None else None,
    )


class SqlAlchemyAuditLogRepository:
    """Implements AuditLogRepositoryPort."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def add(self, entry: AuditLog) -> AuditLog:
        with self._session_factory() as session:
            model = AuditLogModel(
                id=entry.id,
                actor=entry.actor,
                action=entry.action,
                entity=entry.entity,
                entity_id=entry.entity_id,
                before=entry.before,
                after=entry.after,
                request_id=entry.request_id,
                timestamp=entry.timestamp,
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return _to_domain(model)

    async def list_recent(self, limit: int = 100) -> list[AuditLog]:
        statement = select(AuditLogModel).order_by(AuditLogModel.timestamp.desc()).limit(limit)
        with self._session_factory() as session:
            return [_to_domain(model) for model in session.scalars(statement)]
