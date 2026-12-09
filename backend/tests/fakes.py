"""Shared test doubles (no Redis, Celery, torch, FFmpeg or network)."""

from __future__ import annotations

from typing import Any

from backend.application.ports import ComponentHealth
from backend.core.config import Settings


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
