"""Model registry: lazy load, cache hit/miss stats, idle unload."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.application.ports import ProgressCallback
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import ModelName
from backend.infrastructure.external.model_registry import ModelRegistry

REAL_ESRGAN = ModelName("real_esrgan")


class _FakeAdapter:
    name = REAL_ESRGAN
    scale = 4

    def __init__(self) -> None:
        self.loaded = False
        self.unload_count = 0

    @property
    def is_loaded(self) -> bool:
        return self.loaded

    async def load(self) -> None:
        self.loaded = True

    async def unload(self) -> None:
        self.loaded = False
        self.unload_count += 1

    def enhance_frames(
        self, frames_dir: Path, output_dir: Path, on_progress: ProgressCallback
    ) -> int:
        return 0


def _registry(adapter: _FakeAdapter, clock: dict[str, float]) -> ModelRegistry:
    return ModelRegistry(
        {REAL_ESRGAN: lambda: adapter},
        idle_seconds=300,
        clock=lambda: clock["now"],
    )


async def test_registry_loads_once_then_hits() -> None:
    clock = {"now": 0.0}
    adapter = _FakeAdapter()
    registry = _registry(adapter, clock)

    first = await registry.get_or_load(REAL_ESRGAN)
    assert first is adapter
    assert adapter.loaded
    stats = registry.stats(REAL_ESRGAN)
    assert (stats.hits, stats.misses, stats.loaded) == (0, 1, True)

    second = await registry.get_or_load(REAL_ESRGAN)
    assert second is adapter
    stats = registry.stats(REAL_ESRGAN)
    assert (stats.hits, stats.misses) == (1, 1)


async def test_registry_unloads_only_after_the_idle_window() -> None:
    clock = {"now": 0.0}
    adapter = _FakeAdapter()
    registry = _registry(adapter, clock)
    await registry.get_or_load(REAL_ESRGAN)

    clock["now"] = 100.0
    assert await registry.unload_idle() == []
    assert adapter.loaded

    clock["now"] = 301.0
    assert await registry.unload_idle() == [REAL_ESRGAN]
    assert adapter.loaded is False
    assert registry.stats(REAL_ESRGAN).loaded is False


async def test_registry_keeps_model_when_recently_used() -> None:
    clock = {"now": 0.0}
    adapter = _FakeAdapter()
    registry = _registry(adapter, clock)
    await registry.get_or_load(REAL_ESRGAN)

    clock["now"] = 200.0
    registry.mark_used(REAL_ESRGAN)
    clock["now"] = 301.0
    assert await registry.unload_idle() == []
    assert adapter.loaded


async def test_registry_unknown_model_raises() -> None:
    registry = ModelRegistry({}, idle_seconds=1)
    with pytest.raises(ResourceNotFoundError):
        await registry.get_or_load(ModelName("nope"))
