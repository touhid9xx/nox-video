"""Application ports (typing.Protocol). Adapters live in infrastructure/, wired in composition/."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from backend.domain.entities import User
from backend.domain.value_objects import UserId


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


class UserRepositoryPort(Protocol):
    async def get_by_id(self, user_id: UserId) -> User | None: ...

    async def get_by_email(self, email: str) -> User | None: ...

    async def add(self, user: User) -> User: ...


class RefreshTokenBlacklistPort(Protocol):
    """Revoked refresh-token JTIs (Redis-backed in production, in-memory in unit tests)."""

    async def blacklist(self, jti: str, ttl_seconds: int) -> None: ...

    async def is_blacklisted(self, jti: str) -> bool: ...

    def close(self) -> None: ...
