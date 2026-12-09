"""Use case: log in and issue an access/refresh token pair."""

from __future__ import annotations

from dataclasses import dataclass

from backend.application.ports import UserRepositoryPort
from backend.core.security import TokenService, verify_password
from backend.domain.exceptions import AuthenticationError, AuthorizationError


@dataclass(frozen=True, slots=True)
class TokenPair:
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


def issue_token_pair(token_service: TokenService, subject: str) -> TokenPair:
    return TokenPair(
        access_token=token_service.create_access_token(subject),
        refresh_token=token_service.create_refresh_token(subject),
    )


@dataclass
class LoginUser:
    user_repo: UserRepositoryPort
    token_service: TokenService

    async def execute(self, email: str, password: str) -> TokenPair:
        user = await self.user_repo.get_by_email(email.strip().lower())
        if user is None or not verify_password(password, user.hashed_password):
            raise AuthenticationError("Invalid email or password")
        if not user.is_active:
            raise AuthorizationError("User account is disabled")
        return issue_token_pair(self.token_service, str(user.id))
