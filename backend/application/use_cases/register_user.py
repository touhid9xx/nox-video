"""Use case: register a user (hash the password, enforce email uniqueness)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from backend.application.ports import UserRepositoryPort
from backend.core.security import hash_password
from backend.domain.entities import User
from backend.domain.exceptions import DuplicateResourceError
from backend.domain.value_objects import Role, UserId


@dataclass
class RegisterUser:
    user_repo: UserRepositoryPort

    async def execute(self, email: str, password: str, role: Role = Role.VIEWER) -> User:
        normalized_email = email.strip().lower()
        if await self.user_repo.get_by_email(normalized_email) is not None:
            raise DuplicateResourceError(f"A user with email {normalized_email} already exists")
        user = User(
            id=UserId(uuid4()),
            email=normalized_email,
            hashed_password=hash_password(password),
            role=role,
            is_active=True,
            created_at=datetime.now(UTC),
        )
        return await self.user_repo.add(user)
