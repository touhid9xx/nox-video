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
from backend.domain.value_objects import ModelName
from backend.infrastructure.database import Base, Database
from backend.infrastructure.drivers.agent_opencode import FakeLlmAdapter
from backend.infrastructure.drivers.model_mock import mock_model_factory
from backend.infrastructure.drivers.storage_local import LocalVideoStorage
from backend.infrastructure.external.model_registry import ModelRegistry
from backend.infrastructure.external.quality_metrics import SkimageQualityMetrics
from backend.infrastructure.external.redis_refresh_blacklist import RedisRefreshTokenBlacklist
from backend.infrastructure.external.vram_guard import NvmlVramGuard
from backend.infrastructure.repositories.sqlalchemy_audit import SqlAlchemyAuditLogRepository
from backend.infrastructure.repositories.sqlalchemy_comparison_report import (
    SqlAlchemyComparisonReportRepository,
)
from backend.infrastructure.repositories.sqlalchemy_enhancement_run import (
    SqlAlchemyEnhancementRunRepository,
)
from backend.infrastructure.repositories.sqlalchemy_job import SqlAlchemyJobRepository
from backend.infrastructure.repositories.sqlalchemy_kpi import SqlAlchemyKpiRepository
from backend.infrastructure.repositories.sqlalchemy_model_profile import (
    SqlAlchemyModelProfileRepository,
)
from backend.infrastructure.repositories.sqlalchemy_user import SqlAlchemyUserRepository
from backend.infrastructure.repositories.sqlalchemy_video import SqlAlchemyVideoRepository
from backend.interfaces.rate_limit import limiter
from backend.tests.fakes import (
    FakeHealth,
    FakeJobQueue,
    FakeProbe,
    FakeProgressBus,
    FakeVideoIO,
    make_settings,
)


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return make_settings(
        db_url="sqlite+pysqlite:///:memory:",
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
def video_repo(database: Database) -> SqlAlchemyVideoRepository:
    return SqlAlchemyVideoRepository(database.session_factory)


@pytest.fixture
def job_repo(database: Database) -> SqlAlchemyJobRepository:
    return SqlAlchemyJobRepository(database.session_factory)


@pytest.fixture
def kpi_repo(database: Database) -> SqlAlchemyKpiRepository:
    return SqlAlchemyKpiRepository(database.session_factory)


@pytest.fixture
def model_profile_repo(database: Database) -> SqlAlchemyModelProfileRepository:
    return SqlAlchemyModelProfileRepository(database.session_factory)


@pytest.fixture
def run_repo(database: Database) -> SqlAlchemyEnhancementRunRepository:
    return SqlAlchemyEnhancementRunRepository(database.session_factory)


@pytest.fixture
def report_repo(database: Database) -> SqlAlchemyComparisonReportRepository:
    return SqlAlchemyComparisonReportRepository(database.session_factory)


@pytest.fixture
def audit_repo(database: Database) -> SqlAlchemyAuditLogRepository:
    return SqlAlchemyAuditLogRepository(database.session_factory)


@pytest.fixture
def storage(test_settings: Settings) -> LocalVideoStorage:
    return LocalVideoStorage(test_settings)


@pytest.fixture
def probe() -> FakeProbe:
    return FakeProbe()


@pytest.fixture
def video_io() -> FakeVideoIO:
    return FakeVideoIO()


@pytest.fixture
def vram_guard() -> NvmlVramGuard:
    return NvmlVramGuard(limit_mb=5900)


@pytest.fixture
def quality_metrics() -> SkimageQualityMetrics:
    return SkimageQualityMetrics()


@pytest.fixture
def llm() -> FakeLlmAdapter:
    return FakeLlmAdapter()


@pytest.fixture
def model_registry() -> ModelRegistry:
    return ModelRegistry(
        {
            ModelName(name): mock_model_factory(ModelName(name), scale=4)
            for name in ("real_esrgan", "edvr", "swinir")
        },
        idle_seconds=300,
    )


@pytest.fixture
def job_queue() -> FakeJobQueue:
    return FakeJobQueue()


@pytest.fixture
def progress_bus() -> FakeProgressBus:
    return FakeProgressBus()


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
    video_repo: SqlAlchemyVideoRepository,
    job_repo: SqlAlchemyJobRepository,
    model_profile_repo: SqlAlchemyModelProfileRepository,
    run_repo: SqlAlchemyEnhancementRunRepository,
    report_repo: SqlAlchemyComparisonReportRepository,
    audit_repo: SqlAlchemyAuditLogRepository,
    refresh_blacklist: RedisRefreshTokenBlacklist,
    token_service: TokenService,
    storage: LocalVideoStorage,
    probe: FakeProbe,
    job_queue: FakeJobQueue,
    progress_bus: FakeProgressBus,
    video_io: FakeVideoIO,
    model_registry: ModelRegistry,
    vram_guard: NvmlVramGuard,
    quality_metrics: SkimageQualityMetrics,
    llm: FakeLlmAdapter,
    kpi_repo: SqlAlchemyKpiRepository,
) -> Container:
    return Container(
        settings=test_settings,
        health=fake_health,
        database=database,
        user_repo=user_repo,
        video_repo=video_repo,
        job_repo=job_repo,
        model_profile_repo=model_profile_repo,
        run_repo=run_repo,
        report_repo=report_repo,
        audit_repo=audit_repo,
        refresh_blacklist=refresh_blacklist,
        token_service=token_service,
        storage=storage,
        probe=probe,
        job_queue=job_queue,
        progress_bus=progress_bus,
        video_io=video_io,
        model_registry=model_registry,
        vram_guard=vram_guard,
        quality_metrics=quality_metrics,
        llm=llm,
        kpi_repo=kpi_repo,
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
