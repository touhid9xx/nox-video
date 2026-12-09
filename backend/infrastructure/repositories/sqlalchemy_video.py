"""Video repository: ORM model + mapping to the pure domain entity."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Uuid,
    func,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from backend.domain.entities import Video
from backend.domain.exceptions import DuplicateResourceError, ResourceNotFoundError
from backend.domain.value_objects import UserId, VideoId, VideoStatus
from backend.infrastructure.database import Base, as_utc


class VideoModel(Base):
    __tablename__ = "videos"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), index=True, nullable=False
    )
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    width: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    height: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    codec: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    ext: Mapped[str] = mapped_column(String(10), nullable=False, default="mp4")
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=VideoStatus.UPLOADED.value, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )


def _to_domain(model: VideoModel) -> Video:
    return Video(
        id=VideoId(model.id),
        owner_id=UserId(model.owner_id),
        filename=model.filename,
        sha256=model.sha256,
        size_bytes=model.size_bytes,
        duration_seconds=model.duration_seconds,
        width=model.width,
        height=model.height,
        fps=model.fps,
        codec=model.codec,
        ext=model.ext,
        storage_path=model.storage_path,
        status=VideoStatus(model.status),
        created_at=as_utc(model.created_at),
        updated_at=as_utc(model.updated_at),
    )


def _apply(model: VideoModel, video: Video) -> None:
    model.owner_id = video.owner_id
    model.filename = video.filename
    model.sha256 = video.sha256
    model.size_bytes = video.size_bytes
    model.duration_seconds = video.duration_seconds
    model.width = video.width
    model.height = video.height
    model.fps = video.fps
    model.codec = video.codec
    model.ext = video.ext
    model.storage_path = video.storage_path
    model.status = video.status.value
    model.updated_at = video.updated_at


class SqlAlchemyVideoRepository:
    """Implements VideoRepositoryPort (sync SQLAlchemy inside async methods, single-node)."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def add(self, video: Video) -> Video:
        with self._session_factory() as session:
            model = VideoModel(
                id=video.id,
                owner_id=video.owner_id,
                filename=video.filename,
                sha256=video.sha256,
                size_bytes=video.size_bytes,
                duration_seconds=video.duration_seconds,
                width=video.width,
                height=video.height,
                fps=video.fps,
                codec=video.codec,
                ext=video.ext,
                storage_path=video.storage_path,
                status=video.status.value,
                created_at=video.created_at,
                updated_at=video.updated_at,
            )
            session.add(model)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise DuplicateResourceError(
                    f"A video with sha256 {video.sha256} already exists"
                ) from exc
            session.refresh(model)
            return _to_domain(model)

    async def get_by_id(self, video_id: VideoId) -> Video | None:
        with self._session_factory() as session:
            model = session.get(VideoModel, video_id)
            return _to_domain(model) if model is not None else None

    async def get_by_sha256(self, sha256: str) -> Video | None:
        with self._session_factory() as session:
            model = session.scalar(select(VideoModel).where(VideoModel.sha256 == sha256))
            return _to_domain(model) if model is not None else None

    async def list(
        self,
        *,
        owner_id: UserId | None = None,
        status: VideoStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Video]:
        statement = (
            select(VideoModel).order_by(VideoModel.created_at.desc()).limit(limit).offset(offset)
        )
        if owner_id is not None:
            statement = statement.where(VideoModel.owner_id == owner_id)
        if status is not None:
            statement = statement.where(VideoModel.status == status.value)
        with self._session_factory() as session:
            return [_to_domain(model) for model in session.scalars(statement)]

    async def count(
        self, *, owner_id: UserId | None = None, status: VideoStatus | None = None
    ) -> int:
        statement = select(func.count()).select_from(VideoModel)
        if owner_id is not None:
            statement = statement.where(VideoModel.owner_id == owner_id)
        if status is not None:
            statement = statement.where(VideoModel.status == status.value)
        with self._session_factory() as session:
            return int(session.scalar(statement) or 0)

    async def update(self, video: Video) -> Video:
        with self._session_factory() as session:
            model = session.get(VideoModel, video.id)
            if model is None:
                raise ResourceNotFoundError(f"Video {video.id} not found")
            _apply(model, video)
            session.commit()
            session.refresh(model)
            return _to_domain(model)
