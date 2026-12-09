"""SQLAlchemy engine/session ownership. Instantiated only in composition."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, Engine, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.core.config import Settings

# JSONB on Postgres, plain JSON on SQLite (tests).
JSONType = JSON().with_variant(JSONB(), "postgresql")


def as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; normalize to UTC-aware."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


class Base(DeclarativeBase):
    """Declarative base for ORM models (infrastructure only; never imported by domain)."""


class Database:
    """Owns the engine + session factory for the process."""

    def __init__(self, settings: Settings) -> None:
        is_sqlite = settings.db_url.startswith("sqlite")
        connect_args = {"check_same_thread": False} if is_sqlite else {}
        poolclass = StaticPool if is_sqlite and ":memory:" in settings.db_url else None
        self.engine: Engine = create_engine(
            settings.db_url,
            echo=settings.db_echo,
            pool_pre_ping=True,
            connect_args=connect_args,
            **({"poolclass": poolclass} if poolclass is not None else {}),
        )
        self.session_factory: sessionmaker[Session] = sessionmaker(
            bind=self.engine, expire_on_commit=False, class_=Session
        )

    def dispose(self) -> None:
        self.engine.dispose()
