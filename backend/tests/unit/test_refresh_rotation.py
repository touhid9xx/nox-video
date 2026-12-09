"""Refresh rotation: old JTI is revoked, reuse fails, logout revokes, inactive users rejected."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from backend.application.use_cases.login_user import LoginUser
from backend.application.use_cases.logout_user import LogoutUser
from backend.application.use_cases.refresh_token import RefreshToken as RefreshTokenUseCase
from backend.core.security import TokenService, hash_password
from backend.domain.entities import User
from backend.domain.exceptions import AuthenticationError
from backend.domain.value_objects import Role, UserId
from backend.tests.fakes import FakeRefreshBlacklist, FakeUserRepository

PASSWORD = "Sup3r-Secret-Pass!"
SECRET = "unit-test-secret-0123456789abcdef"


def _service() -> TokenService:
    return TokenService(secret=SECRET, access_expire_minutes=15, refresh_expire_days=7)


def _user(*, active: bool = True, email: str = "user@example.com") -> User:
    return User(
        id=UserId(uuid4()),
        email=email,
        hashed_password=hash_password(PASSWORD),
        role=Role.VIEWER,
        is_active=active,
        created_at=datetime.now(UTC),
    )


async def test_refresh_rotates_and_revokes_the_old_token() -> None:
    repo = FakeUserRepository()
    blacklist = FakeRefreshBlacklist()
    service = _service()
    user = await repo.add(_user())
    old_refresh = service.create_refresh_token(str(user.id))

    use_case = RefreshTokenUseCase(user_repo=repo, blacklist=blacklist, token_service=service)
    pair = await use_case.execute(old_refresh)

    assert pair.access_token
    assert pair.refresh_token != old_refresh
    old_claims = service.decode_refresh(old_refresh)
    assert await blacklist.is_blacklisted(str(old_claims["jti"]))

    with pytest.raises(AuthenticationError):
        await use_case.execute(old_refresh)


async def test_refresh_rejects_an_access_token() -> None:
    repo = FakeUserRepository()
    service = _service()
    user = await repo.add(_user())
    use_case = RefreshTokenUseCase(
        user_repo=repo, blacklist=FakeRefreshBlacklist(), token_service=service
    )
    with pytest.raises(AuthenticationError):
        await use_case.execute(service.create_access_token(str(user.id)))


async def test_refresh_rejects_inactive_user() -> None:
    repo = FakeUserRepository()
    service = _service()
    user = await repo.add(_user(active=False))
    use_case = RefreshTokenUseCase(
        user_repo=repo, blacklist=FakeRefreshBlacklist(), token_service=service
    )
    with pytest.raises(AuthenticationError):
        await use_case.execute(service.create_refresh_token(str(user.id)))


async def test_logout_revokes_the_refresh_token() -> None:
    repo = FakeUserRepository()
    blacklist = FakeRefreshBlacklist()
    service = _service()
    user = await repo.add(_user())
    refresh = service.create_refresh_token(str(user.id))

    await LogoutUser(blacklist=blacklist, token_service=service).execute(refresh)

    claims = service.decode_refresh(refresh)
    assert await blacklist.is_blacklisted(str(claims["jti"]))
    with pytest.raises(AuthenticationError):
        await RefreshTokenUseCase(
            user_repo=repo, blacklist=blacklist, token_service=service
        ).execute(refresh)


async def test_login_returns_pair_and_rejects_bad_password() -> None:
    repo = FakeUserRepository()
    service = _service()
    await repo.add(_user(email="login@example.com"))
    use_case = LoginUser(user_repo=repo, token_service=service)

    pair = await use_case.execute("Login@Example.com", PASSWORD)
    assert service.decode_access(pair.access_token)["sub"]
    assert service.decode_refresh(pair.refresh_token)["type"] == "refresh"

    with pytest.raises(AuthenticationError):
        await use_case.execute("login@example.com", "wrong-password")
