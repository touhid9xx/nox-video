"""Composition root: the ONLY place adapters are instantiated."""

from __future__ import annotations

from dataclasses import dataclass

import redis

from backend.application.ports import (
    HealthPort,
    RefreshTokenBlacklistPort,
    UserRepositoryPort,
)
from backend.core.config import Settings
from backend.core.security import TokenService
from backend.infrastructure.database import Database
from backend.infrastructure.external.redis_refresh_blacklist import RedisRefreshTokenBlacklist
from backend.infrastructure.external.system_health import SystemHealth
from backend.infrastructure.repositories.sqlalchemy_user import SqlAlchemyUserRepository


@dataclass
class Container:
    """Object graph handed to the interfaces layer via app.state.container."""

    settings: Settings
    health: HealthPort
    database: Database
    user_repo: UserRepositoryPort
    refresh_blacklist: RefreshTokenBlacklistPort
    token_service: TokenService

    def dispose(self) -> None:
        self.health.close()
        self.refresh_blacklist.close()
        self.database.dispose()


def build_container(settings: Settings) -> Container:
    database = Database(settings)
    redis_client: redis.Redis = redis.Redis.from_url(
        settings.redis_url,
        socket_timeout=settings.redis_timeout_seconds,
        socket_connect_timeout=settings.redis_timeout_seconds,
    )
    return Container(
        settings=settings,
        health=SystemHealth(settings),
        database=database,
        user_repo=SqlAlchemyUserRepository(database.session_factory),
        refresh_blacklist=RedisRefreshTokenBlacklist(redis_client),
        token_service=TokenService.from_settings(settings),
    )
