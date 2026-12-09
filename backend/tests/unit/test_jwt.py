"""TokenService: HS256 access/refresh tokens, type confusion and expiry rejection."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from backend.core.security import TokenService

SECRET = "unit-test-secret-0123456789abcdef"


def _service(secret: str = SECRET) -> TokenService:
    return TokenService(
        secret=secret,
        algorithm="HS256",
        access_expire_minutes=15,
        refresh_expire_days=7,
    )


def test_access_token_roundtrip() -> None:
    service = _service()
    claims = service.decode_access(service.create_access_token("user-1"))
    assert claims["sub"] == "user-1"
    assert claims["type"] == "access"
    assert claims["jti"]


def test_refresh_token_roundtrip() -> None:
    service = _service()
    claims = service.decode_refresh(service.create_refresh_token("user-1"))
    assert claims["type"] == "refresh"


def test_refresh_token_is_not_accepted_as_access() -> None:
    service = _service()
    with pytest.raises(jwt.InvalidTokenError):
        service.decode_access(service.create_refresh_token("user-1"))


def test_try_decode_returns_none_for_garbage() -> None:
    assert _service().try_decode_access("not-a-token") is None


def test_wrong_secret_is_rejected() -> None:
    token = _service().create_access_token("user-1")
    with pytest.raises(jwt.InvalidSignatureError):
        _service(secret="another-secret-0123456789abcdef").decode_access(token)


def test_expired_token_is_rejected() -> None:
    now = datetime.now(UTC)
    expired = jwt.encode(
        {
            "sub": "user-1",
            "type": "access",
            "jti": "abc",
            "iat": int((now - timedelta(minutes=10)).timestamp()),
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        },
        SECRET,
        algorithm="HS256",
    )
    assert _service().try_decode_access(expired) is None
