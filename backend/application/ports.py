"""Application ports (typing.Protocol). Adapters live in infrastructure/, wired in composition/."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ComponentHealth:
    """Health result for one infrastructure component (vendor-free DTO)."""

    name: str
    ok: bool
    detail: str = ""


class HealthPort(Protocol):
    """Readiness checks for the dependencies the API needs to serve traffic."""

    async def check_db(self) -> ComponentHealth: ...

    async def check_redis(self) -> ComponentHealth: ...

    async def check_llm(self) -> ComponentHealth: ...

    async def check_gpu(self) -> ComponentHealth: ...

    async def check_ffmpeg(self) -> ComponentHealth: ...

    def close(self) -> None: ...
