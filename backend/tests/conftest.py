"""Shared fixtures: fake ports + an app wired with a test container (no real Redis/GPU/LLM)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import fakeredis
import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.composition.app_factory import create_app
from backend.composition.container import Container
from backend.core.config import Settings
from backend.core.security import TokenService
from backend.infrastructure.database import Base, Database
from backend.infrastructure.external.redis_refresh_blacklist import RedisRefreshTokenBlacklist
from backend.infrastructure.repositories.sqlalchemy_user import SqlAlchemyUserRepository
from backend.interfaces.rate_limit import limiter
from backend.tests.fakes import FakeHealth, make_settings


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return make_settings(
        db_url=f"sqlite+pysqlite:///{tmp_path / 'vsr-test.db'}",
        video_storage_root=tmp_path / "videos",
        video_tmp_root=tmp_path / "tmp",
        video_artifacts_root=tmp_path / "artifacts",
        model_dir=tmp_path / "models",
    )


@pytest.fixture
def fake_health() -> FakeHealth:
    return FakeHealth()


@pytest.fixture
def database(test_settings: Settings) -> Iterator[Database]:
    database = Database(test_settings)
    Base.metadata.create_all(database.engine)
    yield database
    database.dispose()


@pytest.fixture
def user_repo(database: Database) -> SqlAlchemyUserRepository:
    return SqlAlchemyUserRepository(database.session_factory)


@pytest.fixture
def refresh_blacklist() -> RedisRefreshTokenBlacklist:
    return RedisRefreshTokenBlacklist(fakeredis.FakeRedis())


@pytest.fixture
def token_service(test_settings: Settings) -> TokenService:
    return TokenService.from_settings(test_settings)


@pytest.fixture
def container(
    test_settings: Settings,
    fake_health: FakeHealth,
    database: Database,
    user_repo: SqlAlchemyUserRepository,
    refresh_blacklist: RedisRefreshTokenBlacklist,
    token_service: TokenService,
) -> Container:
    return Container(
        settings=test_settings,
        health=fake_health,
        database=database,
        user_repo=user_repo,
        refresh_blacklist=refresh_blacklist,
        token_service=token_service,
    )


@pytest.fixture
def app(test_settings: Settings, container: Container) -> FastAPI:
    application = create_app(test_settings)
    # Bypass the lifespan: unit/integration tests never touch real DB/Redis/GPU clients.
    application.state.container = container
    return application


@pytest.fixture(autouse=True)
def _rate_limiter() -> Iterator[None]:
    """Keep slowapi out of the way except in the dedicated rate-limit test."""
    limiter.reset()
    limiter.enabled = False
    yield
    limiter.enabled = True
    limiter.reset()


@pytest_asyncio.fixture
async def async_client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
