"""Security primitives: Argon2id hashing, password policy, HS256 JWT + rotation support."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

import jwt
from passlib.context import CryptContext

from backend.core.config import Settings

TokenType = Literal["access", "refresh"]

MIN_PASSWORD_LENGTH = 12

_pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


# --- Passwords ----------------------------------------------------------------


def hash_password(password: str) -> str:
    return str(_pwd_context.hash(password))


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bool(_pwd_context.verify(plain_password, hashed_password))


def validate_password_strength(password: str) -> str:
    """Enforce >= 12 chars with upper, lower, digit and symbol; returns the password."""
    problems: list[str] = []
    if len(password) < MIN_PASSWORD_LENGTH:
        problems.append(f"at least {MIN_PASSWORD_LENGTH} characters")
    if not any(character.isupper() for character in password):
        problems.append("one uppercase letter")
    if not any(character.islower() for character in password):
        problems.append("one lowercase letter")
    if not any(character.isdigit() for character in password):
        problems.append("one digit")
    if not any(not character.isalnum() for character in password):
        problems.append("one symbol")
    if problems:
        raise ValueError("Password must contain " + ", ".join(problems) + ".")
    return password


# --- Tokens -------------------------------------------------------------------


class TokenService:
    """Issues and validates HS256 access/refresh tokens (rotation handled by use cases)."""

    def __init__(
        self,
        secret: str,
        algorithm: str = "HS256",
        access_expire_minutes: int = 15,
        refresh_expire_days: int = 7,
    ) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._access_expire_minutes = access_expire_minutes
        self._refresh_expire_days = refresh_expire_days

    @classmethod
    def from_settings(cls, settings: Settings) -> TokenService:
        return cls(
            secret=settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
            access_expire_minutes=settings.jwt_access_token_expire_minutes,
            refresh_expire_days=settings.jwt_refresh_token_expire_days,
        )

    def create_access_token(self, subject: str) -> str:
        return self._create(subject, "access")

    def create_refresh_token(self, subject: str) -> str:
        return self._create(subject, "refresh")

    def _create(self, subject: str, token_type: TokenType) -> str:
        now = datetime.now(UTC)
        if token_type == "access":
            expires_at = now + timedelta(minutes=self._access_expire_minutes)
        else:
            expires_at = now + timedelta(days=self._refresh_expire_days)
        payload: dict[str, Any] = {
            "sub": subject,
            "type": token_type,
            "jti": uuid4().hex,
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
        }
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def decode(self, token: str) -> dict[str, Any]:
        claims: dict[str, Any] = jwt.decode(token, self._secret, algorithms=[self._algorithm])
        return claims

    def decode_access(self, token: str) -> dict[str, Any]:
        claims = self.decode(token)
        if claims.get("type") != "access":
            raise jwt.InvalidTokenError("expected an access token")
        return claims

    def decode_refresh(self, token: str) -> dict[str, Any]:
        claims = self.decode(token)
        if claims.get("type") != "refresh":
            raise jwt.InvalidTokenError("expected a refresh token")
        return claims

    def try_decode_access(self, token: str) -> dict[str, Any] | None:
        try:
            return self.decode_access(token)
        except jwt.InvalidTokenError:
            return None

    def try_decode_refresh(self, token: str) -> dict[str, Any] | None:
        try:
            return self.decode_refresh(token)
        except jwt.InvalidTokenError:
            return None


# --- Backwards-compatible helpers (Settings-based) ----------------------------


def create_access_token(subject: str, settings: Settings) -> str:
    return TokenService.from_settings(settings).create_access_token(subject)


def create_refresh_token(subject: str, settings: Settings) -> str:
    return TokenService.from_settings(settings).create_refresh_token(subject)


def decode_token(token: str, settings: Settings) -> dict[str, Any]:
    return TokenService.from_settings(settings).decode(token)
