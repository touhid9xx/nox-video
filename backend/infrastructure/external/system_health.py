"""Concrete health checks. Owns the DB/Redis/httpx/NVML I/O (infrastructure layer)."""

from __future__ import annotations

import asyncio
import shutil

import httpx
import pynvml
import redis
from sqlalchemy import create_engine, text

from backend.application.ports import ComponentHealth
from backend.core.config import Settings


class SystemHealth:
    """Implements HealthPort for the API process. Clients are lazy: no I/O at construction."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._engine = create_engine(settings.db_url, echo=settings.db_echo, pool_pre_ping=True)
        self._redis = redis.Redis.from_url(
            settings.redis_url,
            socket_timeout=settings.redis_timeout_seconds,
            socket_connect_timeout=settings.redis_timeout_seconds,
        )
        self._http = httpx.Client(timeout=5.0)
        self._closed = False

    async def check_db(self) -> ComponentHealth:
        return await asyncio.to_thread(self._check_db_sync)

    def _check_db_sync(self) -> ComponentHealth:
        try:
            with self._engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001 - health check must report, not raise
            return ComponentHealth("db", False, f"{type(exc).__name__}: {exc}")
        return ComponentHealth("db", True, f"SELECT 1 ok ({self._engine.dialect.name})")

    async def check_redis(self) -> ComponentHealth:
        return await asyncio.to_thread(self._check_redis_sync)

    def _check_redis_sync(self) -> ComponentHealth:
        try:
            pong = bool(self._redis.ping())
        except Exception as exc:  # noqa: BLE001
            return ComponentHealth("redis", False, f"{type(exc).__name__}: {exc}")
        return ComponentHealth("redis", True, "PONG" if pong else "unexpected reply")

    async def check_llm(self) -> ComponentHealth:
        return await asyncio.to_thread(self._check_llm_sync)

    def _check_llm_sync(self) -> ComponentHealth:
        if self._settings.llm_adapter == "fake":
            return ComponentHealth("llm", True, "fake adapter (no network)")
        try:
            response = self._http.head(self._settings.llm_base_url, follow_redirects=True)
        except Exception as exc:  # noqa: BLE001
            return ComponentHealth("llm", False, f"{type(exc).__name__}: {exc}")
        return ComponentHealth(
            "llm",
            response.status_code < 500,
            f"HEAD {self._settings.llm_base_url} -> {response.status_code}",
        )

    async def check_gpu(self) -> ComponentHealth:
        return await asyncio.to_thread(self._check_gpu_sync)

    def _check_gpu_sync(self) -> ComponentHealth:
        try:
            pynvml.nvmlInit()
            try:
                handle = pynvml.nvmlDeviceGetHandleByIndex(self._settings.gpu_device_index)
                memory = pynvml.nvmlDeviceGetMemoryInfo(handle)
                raw_name = pynvml.nvmlDeviceGetName(handle)
                name = raw_name.decode() if isinstance(raw_name, bytes) else str(raw_name)
                total_mb = int(memory.total // (1024 * 1024))
                free_mb = int(memory.free // (1024 * 1024))
                return ComponentHealth("gpu", True, f"{name} total_mb={total_mb} free_mb={free_mb}")
            finally:
                pynvml.nvmlShutdown()
        except Exception as exc:  # noqa: BLE001
            return ComponentHealth("gpu", False, f"{type(exc).__name__}: {exc}")

    async def check_ffmpeg(self) -> ComponentHealth:
        return self._check_ffmpeg_sync()

    def _check_ffmpeg_sync(self) -> ComponentHealth:
        missing = [binary for binary in ("ffmpeg", "ffprobe") if shutil.which(binary) is None]
        if missing:
            return ComponentHealth("ffmpeg", False, f"missing on PATH: {', '.join(missing)}")
        return ComponentHealth("ffmpeg", True, "ffmpeg + ffprobe on PATH")

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._engine.dispose()
        self._redis.close()
        self._http.close()
