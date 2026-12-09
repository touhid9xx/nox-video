"""User repository: SQLAlchemy 2.x ORM model + mapping to the pure domain entity."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, Uuid, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from backend.domain.entities import User
from backend.domain.exceptions import DuplicateResourceError
from backend.domain.value_objects import Role, UserId
from backend.infrastructure.database import Base


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default=Role.VIEWER.value)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )


def _to_domain(model: UserModel) -> User:
    created_at = model.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    return User(
        id=UserId(model.id),
        email=model.email,
        hashed_password=model.hashed_password,
        role=Role(model.role),
        is_active=model.is_active,
        created_at=created_at,
    )


class SqlAlchemyUserRepository:
    """Implements UserRepositoryPort.

    The SQLAlchemy call is synchronous inside the async method: acceptable for the
    single-node deployment of this project (wrap in a threadpool if it grows).
    """

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def get_by_id(self, user_id: UserId) -> User | None:
        with self._session_factory() as session:
            model = session.get(UserModel, user_id)
            return _to_domain(model) if model is not None else None

    async def get_by_email(self, email: str) -> User | None:
        with self._session_factory() as session:
            model = session.scalar(
                select(UserModel).where(UserModel.email == email.strip().lower())
            )
            return _to_domain(model) if model is not None else None

    async def add(self, user: User) -> User:
        with self._session_factory() as session:
            model = UserModel(
                id=user.id,
                email=user.email,
                hashed_password=user.hashed_password,
                role=user.role.value,
                is_active=user.is_active,
                created_at=user.created_at,
            )
            session.add(model)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise DuplicateResourceError(
                    f"A user with email {user.email} already exists"
                ) from exc
            session.refresh(model)
            return _to_domain(model)
