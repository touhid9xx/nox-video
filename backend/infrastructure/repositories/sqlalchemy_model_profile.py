"""ModelProfile repository (one row per model adapter, upserted by name)."""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import Boolean, Integer, String, Uuid, select
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from backend.domain.entities import ModelProfile
from backend.domain.value_objects import ModelName
from backend.infrastructure.database import Base


class ModelProfileModel(Base):
    __tablename__ = "model_profiles"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    scale_factor: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    default_tile_size: Mapped[int] = mapped_column(Integer, nullable=False, default=256)
    fp16: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    checkpoint_path: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    checkpoint_sha256: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    notes: Mapped[str] = mapped_column(String(2048), nullable=False, default="")


def _to_domain(model: ModelProfileModel) -> ModelProfile:
    return ModelProfile(
        id=model.id,
        name=ModelName(model.name),
        scale_factor=model.scale_factor,
        default_tile_size=model.default_tile_size,
        fp16=model.fp16,
        checkpoint_path=model.checkpoint_path,
        checkpoint_sha256=model.checkpoint_sha256,
        notes=model.notes,
    )


class SqlAlchemyModelProfileRepository:
    """Implements ModelProfileRepositoryPort."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def upsert(self, profile: ModelProfile) -> ModelProfile:
        with self._session_factory() as session:
            model = session.scalar(
                select(ModelProfileModel).where(ModelProfileModel.name == profile.name)
            )
            if model is None:
                model = ModelProfileModel(id=profile.id, name=profile.name)
                session.add(model)
            model.scale_factor = profile.scale_factor
            model.default_tile_size = profile.default_tile_size
            model.fp16 = profile.fp16
            model.checkpoint_path = profile.checkpoint_path
            model.checkpoint_sha256 = profile.checkpoint_sha256
            model.notes = profile.notes
            session.commit()
            session.refresh(model)
            return _to_domain(model)

    async def get_by_name(self, name: ModelName) -> ModelProfile | None:
        with self._session_factory() as session:
            model = session.scalar(select(ModelProfileModel).where(ModelProfileModel.name == name))
            return _to_domain(model) if model is not None else None

    async def list_all(self) -> list[ModelProfile]:
        with self._session_factory() as session:
            models = session.scalars(select(ModelProfileModel).order_by(ModelProfileModel.name))
            return [_to_domain(model) for model in models]
