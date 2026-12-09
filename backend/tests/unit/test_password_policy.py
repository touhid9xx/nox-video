"""Password policy: >= 12 chars, upper, lower, digit, symbol (Pydantic-enforced on register)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.core.security import validate_password_strength
from backend.interfaces.schemas.auth import RegisterRequest

VALID_PASSWORD = "Sup3r-Secret-Pass!"


def test_accepts_strong_password() -> None:
    assert validate_password_strength(VALID_PASSWORD) == VALID_PASSWORD


@pytest.mark.parametrize(
    ("password", "expected"),
    [
        ("Short1!", "at least 12 characters"),
        ("lowercase-only-1!", "one uppercase letter"),
        ("UPPERCASE-ONLY-1!", "one lowercase letter"),
        ("NoDigitsHere!!", "one digit"),
        ("NoSymbols1234", "one symbol"),
    ],
)
def test_rejects_weak_password(password: str, expected: str) -> None:
    with pytest.raises(ValueError, match=expected):
        validate_password_strength(password)


def test_register_schema_enforces_policy() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(email="user@example.com", password="weak-password")


def test_register_schema_accepts_valid_password() -> None:
    request = RegisterRequest(email="user@example.com", password=VALID_PASSWORD)
    assert request.email == "user@example.com"
