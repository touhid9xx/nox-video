"""SQLAlchemy engine/session ownership. Instantiated only in composition."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.core.config import Settings


class Base(DeclarativeBase):
    """Declarative base for ORM models (infrastructure only; never imported by domain)."""


class Database:
    """Owns the engine + session factory for the process."""

    def __init__(self, settings: Settings) -> None:
        connect_args = {"check_same_thread": False} if settings.db_url.startswith("sqlite") else {}
        self.engine: Engine = create_engine(
            settings.db_url,
            echo=settings.db_echo,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
        self.session_factory: sessionmaker[Session] = sessionmaker(
            bind=self.engine, expire_on_commit=False, class_=Session
        )

    def dispose(self) -> None:
        self.engine.dispose()
