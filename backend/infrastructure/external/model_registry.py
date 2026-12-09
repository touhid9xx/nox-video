"""Lazy-loading model registry with cache hit/miss accounting and idle auto-unload.

Assumes serialized GPU use (the worker runs with concurrency=1); the idle monitor
thread only unloads models that have not been used inside the idle window.
"""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from backend.application.ports import ModelAdapterPort
from backend.core.logging import get_logger
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import ModelName
from backend.infrastructure.external.prometheus_collectors import observe_model_cache

ModelFactory = Callable[[], ModelAdapterPort]

log = get_logger("vsr.model_registry")


@dataclass(frozen=True, slots=True)
class ModelCacheStats:
    hits: int
    misses: int
    loaded: bool


class ModelRegistry:
    """Implements ModelRegistryPort."""

    def __init__(
        self,
        factories: Mapping[ModelName, ModelFactory],
        *,
        idle_seconds: int,
        clock: Callable[[], float] = time.monotonic,
        monitor_interval_seconds: float = 60.0,
    ) -> None:
        self._factories = dict(factories)
        self._idle_seconds = idle_seconds
        self._clock = clock
        self._monitor_interval_seconds = monitor_interval_seconds
        self._adapters: dict[ModelName, ModelAdapterPort] = {}
        self._last_used: dict[ModelName, float] = {}
        self._hits: dict[ModelName, int] = {}
        self._misses: dict[ModelName, int] = {}
        self._lock = threading.Lock()
        self._monitor: threading.Thread | None = None
        self._stop_monitor = threading.Event()

    def stats(self, name: ModelName) -> ModelCacheStats:
        return ModelCacheStats(
            hits=self._hits.get(name, 0),
            misses=self._misses.get(name, 0),
            loaded=name in self._adapters,
        )

    async def get_or_load(self, name: ModelName) -> ModelAdapterPort:
        adapter = self._adapters.get(name)
        if adapter is not None:
            self._hits[name] = self._hits.get(name, 0) + 1
            self._last_used[name] = self._clock()
            observe_model_cache(str(name), hit=True)
            return adapter

        factory = self._factories.get(name)
        if factory is None:
            raise ResourceNotFoundError(f"Unknown model '{name}'")

        self._misses[name] = self._misses.get(name, 0) + 1
        observe_model_cache(str(name), hit=False)
        adapter = factory()
        await adapter.load()
        self._adapters[name] = adapter
        self._last_used[name] = self._clock()
        log.info("model_loaded", model=str(name))
        return adapter

    def mark_used(self, name: ModelName) -> None:
        if name in self._adapters:
            self._last_used[name] = self._clock()

    async def unload(self, name: ModelName) -> None:
        with self._lock:
            adapter = self._adapters.pop(name, None)
            self._last_used.pop(name, None)
        if adapter is not None:
            await adapter.unload()
            log.info("model_unloaded", model=str(name))

    async def unload_idle(self, now: float | None = None) -> list[ModelName]:
        current = self._clock() if now is None else now
        candidates = [
            name
            for name, last_used in list(self._last_used.items())
            if current - last_used >= self._idle_seconds
        ]
        unloaded: list[ModelName] = []
        for name in candidates:
            # Re-check: a job may have touched the model since the snapshot.
            if current - self._last_used.get(name, current) < self._idle_seconds:
                continue
            await self.unload(name)
            unloaded.append(name)
        return unloaded

    def start_idle_monitor(self) -> None:
        if self._monitor is not None and self._monitor.is_alive():
            return
        self._stop_monitor.clear()
        self._monitor = threading.Thread(
            target=self._monitor_loop, name="model-idle-unloader", daemon=True
        )
        self._monitor.start()

    def stop_idle_monitor(self) -> None:
        self._stop_monitor.set()
        monitor = self._monitor
        if monitor is not None:
            monitor.join(timeout=5)
        self._monitor = None

    def _monitor_loop(self) -> None:
        while not self._stop_monitor.wait(self._monitor_interval_seconds):
            unloaded = asyncio.run(self.unload_idle())
            if unloaded:
                log.info("models_unloaded_idle", models=[str(name) for name in unloaded])
