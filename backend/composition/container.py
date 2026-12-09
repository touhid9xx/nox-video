"""Composition root: the ONLY place adapters are instantiated."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import redis

from backend.application.ports import (
    AuditLogRepositoryPort,
    ComparisonReportRepositoryPort,
    EnhancementRunRepositoryPort,
    HealthPort,
    JobQueuePort,
    JobRepositoryPort,
    KpiRepositoryPort,
    LlmPort,
    ModelAdapterPort,
    ModelProfileRepositoryPort,
    ModelRegistryPort,
    ProbePort,
    ProgressBusPort,
    QualityMetricsPort,
    RefreshTokenBlacklistPort,
    StoragePort,
    UserRepositoryPort,
    VideoIOPort,
    VideoRepositoryPort,
    VramGuardPort,
)
from backend.core.config import Settings
from backend.core.security import TokenService
from backend.domain.value_objects import ModelName
from backend.infrastructure.database import Database
from backend.infrastructure.drivers.agent_opencode import FakeLlmAdapter, OpenCodeLlmAdapter
from backend.infrastructure.drivers.model_mock import mock_model_factory
from backend.infrastructure.drivers.storage_local import LocalVideoStorage
from backend.infrastructure.drivers.video_io_ffmpeg import FfmpegVideoIO
from backend.infrastructure.drivers.video_probe_ffprobe import FfprobeVideoProbe
from backend.infrastructure.external.celery_queue import CeleryJobQueue, create_celery_app
from backend.infrastructure.external.model_registry import ModelRegistry
from backend.infrastructure.external.quality_metrics import SkimageQualityMetrics
from backend.infrastructure.external.redis_pubsub_progress import RedisProgressBus
from backend.infrastructure.external.redis_refresh_blacklist import RedisRefreshTokenBlacklist
from backend.infrastructure.external.system_health import SystemHealth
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

_MODEL_NAMES = ("real_esrgan", "edvr", "swinir")


@dataclass
class Container:
    """Object graph handed to the interfaces layer via app.state.container."""

    settings: Settings
    health: HealthPort
    database: Database
    user_repo: UserRepositoryPort
    video_repo: VideoRepositoryPort
    job_repo: JobRepositoryPort
    model_profile_repo: ModelProfileRepositoryPort
    run_repo: EnhancementRunRepositoryPort
    report_repo: ComparisonReportRepositoryPort
    audit_repo: AuditLogRepositoryPort
    refresh_blacklist: RefreshTokenBlacklistPort
    token_service: TokenService
    storage: StoragePort
    probe: ProbePort
    job_queue: JobQueuePort
    progress_bus: ProgressBusPort
    video_io: VideoIOPort
    model_registry: ModelRegistryPort
    vram_guard: VramGuardPort
    quality_metrics: QualityMetricsPort
    llm: LlmPort
    kpi_repo: KpiRepositoryPort

    async def dispose(self) -> None:
        self.model_registry.stop_idle_monitor()
        await self.llm.aclose()
        self.health.close()
        self.refresh_blacklist.close()
        self.progress_bus.close()
        self.database.dispose()


def _redis_client(settings: Settings) -> redis.Redis:
    return redis.Redis.from_url(
        settings.redis_url,
        socket_timeout=settings.redis_timeout_seconds,
        socket_connect_timeout=settings.redis_timeout_seconds,
    )


def _build_real_esrgan(settings: Settings, vram_guard: VramGuardPort) -> ModelAdapterPort:
    # Imported lazily so MODEL_MODE=mock never pays the torch import cost.
    from backend.infrastructure.drivers.model_realesrgan import RealEsrganAdapter

    return RealEsrganAdapter(settings, vram_guard)


def _build_swinir(settings: Settings, vram_guard: VramGuardPort) -> ModelAdapterPort:
    from backend.infrastructure.drivers.model_swinir import SwinIRAdapter

    return SwinIRAdapter(settings, vram_guard, tile_size=min(settings.model_default_tile_size, 128))


def _build_edvr(settings: Settings, vram_guard: VramGuardPort) -> ModelAdapterPort:
    from backend.infrastructure.drivers.model_edvr import EdvrAdapter

    return EdvrAdapter(settings, vram_guard, tile_size=min(settings.model_default_tile_size, 128))


def _model_factories(
    settings: Settings, vram_guard: VramGuardPort
) -> dict[ModelName, Callable[[], ModelAdapterPort]]:
    if settings.model_mode == "mock":
        return {
            ModelName(name): mock_model_factory(ModelName(name), scale=4) for name in _MODEL_NAMES
        }
    return {
        ModelName("real_esrgan"): lambda: _build_real_esrgan(settings, vram_guard),
        ModelName("swinir"): lambda: _build_swinir(settings, vram_guard),
        ModelName("edvr"): lambda: _build_edvr(settings, vram_guard),
    }


def build_container(settings: Settings) -> Container:
    database = Database(settings)
    redis_client = _redis_client(settings)
    progress_redis = _redis_client(settings)
    vram_guard = NvmlVramGuard(settings.gpu_vram_limit_mb, settings.gpu_device_index)
    return Container(
        settings=settings,
        health=SystemHealth(settings),
        database=database,
        user_repo=SqlAlchemyUserRepository(database.session_factory),
        video_repo=SqlAlchemyVideoRepository(database.session_factory),
        job_repo=SqlAlchemyJobRepository(database.session_factory),
        model_profile_repo=SqlAlchemyModelProfileRepository(database.session_factory),
        run_repo=SqlAlchemyEnhancementRunRepository(database.session_factory),
        report_repo=SqlAlchemyComparisonReportRepository(database.session_factory),
        audit_repo=SqlAlchemyAuditLogRepository(database.session_factory),
        refresh_blacklist=RedisRefreshTokenBlacklist(redis_client),
        token_service=TokenService.from_settings(settings),
        storage=LocalVideoStorage(settings),
        probe=FfprobeVideoProbe(settings),
        job_queue=CeleryJobQueue(create_celery_app(settings)),
        progress_bus=RedisProgressBus(progress_redis),
        video_io=FfmpegVideoIO(settings),
        model_registry=ModelRegistry(
            _model_factories(settings, vram_guard),
            idle_seconds=settings.model_idle_unload_seconds,
        ),
        vram_guard=vram_guard,
        quality_metrics=SkimageQualityMetrics(),
        llm=(FakeLlmAdapter() if settings.llm_adapter == "fake" else OpenCodeLlmAdapter(settings)),
        kpi_repo=SqlAlchemyKpiRepository(database.session_factory),
    )
