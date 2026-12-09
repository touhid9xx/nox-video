"""Composition root: the ONLY place adapters are instantiated."""

from __future__ import annotations

from dataclasses import dataclass

import redis

from backend.application.ports import (
    AuditLogRepositoryPort,
    ComparisonReportRepositoryPort,
    EnhancementRunRepositoryPort,
    HealthPort,
    JobQueuePort,
    JobRepositoryPort,
    ModelProfileRepositoryPort,
    ProbePort,
    ProgressBusPort,
    RefreshTokenBlacklistPort,
    StoragePort,
    UserRepositoryPort,
    VideoRepositoryPort,
)
from backend.core.config import Settings
from backend.core.security import TokenService
from backend.infrastructure.database import Database
from backend.infrastructure.drivers.storage_local import LocalVideoStorage
from backend.infrastructure.drivers.video_probe_ffprobe import FfprobeVideoProbe
from backend.infrastructure.external.celery_queue import CeleryJobQueue, create_celery_app
from backend.infrastructure.external.redis_pubsub_progress import RedisProgressBus
from backend.infrastructure.external.redis_refresh_blacklist import RedisRefreshTokenBlacklist
from backend.infrastructure.external.system_health import SystemHealth
from backend.infrastructure.repositories.sqlalchemy_audit import SqlAlchemyAuditLogRepository
from backend.infrastructure.repositories.sqlalchemy_comparison_report import (
    SqlAlchemyComparisonReportRepository,
)
from backend.infrastructure.repositories.sqlalchemy_enhancement_run import (
    SqlAlchemyEnhancementRunRepository,
)
from backend.infrastructure.repositories.sqlalchemy_job import SqlAlchemyJobRepository
from backend.infrastructure.repositories.sqlalchemy_model_profile import (
    SqlAlchemyModelProfileRepository,
)
from backend.infrastructure.repositories.sqlalchemy_user import SqlAlchemyUserRepository
from backend.infrastructure.repositories.sqlalchemy_video import SqlAlchemyVideoRepository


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

    def dispose(self) -> None:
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


def build_container(settings: Settings) -> Container:
    database = Database(settings)
    redis_client = _redis_client(settings)
    progress_redis = _redis_client(settings)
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
    )
