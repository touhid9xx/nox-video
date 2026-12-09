"""Shared test doubles (no Redis, Celery, torch, FFmpeg or network)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.application.ports import ComponentHealth, VideoMetadata
from backend.core.config import Settings
from backend.domain.entities import User
from backend.domain.exceptions import DuplicateResourceError
from backend.domain.value_objects import UserId


def make_settings(**overrides: Any) -> Settings:
    """Build isolated test Settings (ignores any local .env, no GPU/Redis needed)."""
    values: dict[str, Any] = {
        "_env_file": None,
        "llm_adapter": "fake",
        "model_mode": "mock",
        "db_url": "sqlite+pysqlite:///:memory:",
    }
    values.update(overrides)
    return Settings(**values)


class FakeHealth:
    """In-memory HealthPort for unit tests."""

    def __init__(self) -> None:
        self.results: dict[str, ComponentHealth] = {
            name: ComponentHealth(name, True, "fake")
            for name in ("db", "redis", "llm", "gpu", "ffmpeg")
        }
        self.closed = False

    async def check_db(self) -> ComponentHealth:
        return self.results["db"]

    async def check_redis(self) -> ComponentHealth:
        return self.results["redis"]

    async def check_llm(self) -> ComponentHealth:
        return self.results["llm"]

    async def check_gpu(self) -> ComponentHealth:
        return self.results["gpu"]

    async def check_ffmpeg(self) -> ComponentHealth:
        return self.results["ffmpeg"]

    def close(self) -> None:
        self.closed = True


class FakeUserRepository:
    """In-memory UserRepositoryPort."""

    def __init__(self) -> None:
        self.users: dict[UserId, User] = {}

    async def get_by_id(self, user_id: UserId) -> User | None:
        return self.users.get(user_id)

    async def get_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        return next((user for user in self.users.values() if user.email == normalized), None)

    async def add(self, user: User) -> User:
        if await self.get_by_email(user.email) is not None:
            raise DuplicateResourceError(f"A user with email {user.email} already exists")
        self.users[user.id] = user
        return user


class FakeProbe:
    """In-memory ProbePort: returns configurable metadata, records probed paths."""

    def __init__(self) -> None:
        self.metadata = VideoMetadata(
            width=640, height=360, duration_seconds=10.0, fps=30.0, codec="h264"
        )
        self.calls: list[Path] = []
        self.error: Exception | None = None

    async def probe(self, path: Path) -> VideoMetadata:
        self.calls.append(path)
        if self.error is not None:
            raise self.error
        return self.metadata


class FakeRefreshBlacklist:
    """In-memory RefreshTokenBlacklistPort."""

    def __init__(self) -> None:
        self.revoked: dict[str, int] = {}
        self.closed = False

    async def blacklist(self, jti: str, ttl_seconds: int) -> None:
        self.revoked[jti] = ttl_seconds

    async def is_blacklisted(self, jti: str) -> bool:
        return jti in self.revoked

    def close(self) -> None:
        self.closed = True
