"""Refresh-token JTI blacklist backed by Redis (TTL-bound to the token lifetime)."""

from __future__ import annotations

import redis

KEY_PREFIX = "vsr:refresh_blacklist"


class RedisRefreshTokenBlacklist:
    """Implements RefreshTokenBlacklistPort. The Redis client is injected by composition."""

    def __init__(self, client: redis.Redis) -> None:
        self._client = client

    async def blacklist(self, jti: str, ttl_seconds: int) -> None:
        self._client.setex(f"{KEY_PREFIX}:{jti}", max(1, ttl_seconds), "1")

    async def is_blacklisted(self, jti: str) -> bool:
        return bool(self._client.exists(f"{KEY_PREFIX}:{jti}"))

    def close(self) -> None:
        self._client.close()
