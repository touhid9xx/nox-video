"""Use case: rotate a refresh token (blacklist the old JTI, issue a new pair)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from backend.application.ports import RefreshTokenBlacklistPort, UserRepositoryPort
from backend.application.use_cases.login_user import TokenPair, issue_token_pair
from backend.core.security import TokenService
from backend.domain.exceptions import AuthenticationError
from backend.domain.value_objects import UserId


@dataclass
class RefreshToken:
    user_repo: UserRepositoryPort
    blacklist: RefreshTokenBlacklistPort
    token_service: TokenService

    async def execute(self, refresh_token: str) -> TokenPair:
        claims = self.token_service.try_decode_refresh(refresh_token)
        if claims is None:
            raise AuthenticationError("Invalid or expired refresh token")

        jti = str(claims.get("jti", ""))
        subject = str(claims.get("sub", ""))
        expires_at = int(claims.get("exp", 0))
        if not jti or not subject:
            raise AuthenticationError("Invalid refresh token claims")

        if await self.blacklist.is_blacklisted(jti):
            raise AuthenticationError("Refresh token has been revoked")

        try:
            user_id = UserId(UUID(subject))
        except ValueError as exc:
            raise AuthenticationError("Invalid refresh token subject") from exc

        user = await self.user_repo.get_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User is no longer active")

        remaining_ttl = max(1, expires_at - int(datetime.now(UTC).timestamp()))
        await self.blacklist.blacklist(jti, remaining_ttl)
        return issue_token_pair(self.token_service, subject)
