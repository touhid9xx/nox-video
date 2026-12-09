"""Use case: log out by revoking the refresh token's JTI (idempotent)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from backend.application.ports import RefreshTokenBlacklistPort
from backend.core.security import TokenService


@dataclass
class LogoutUser:
    blacklist: RefreshTokenBlacklistPort
    token_service: TokenService

    async def execute(self, refresh_token: str) -> None:
        claims = self.token_service.try_decode_refresh(refresh_token)
        if claims is None:
            # Already invalid/expired: logout stays idempotent.
            return
        jti = str(claims.get("jti", ""))
        if not jti:
            return
        expires_at = int(claims.get("exp", 0))
        remaining_ttl = max(1, expires_at - int(datetime.now(UTC).timestamp()))
        await self.blacklist.blacklist(jti, remaining_ttl)
