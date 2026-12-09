"""Domain entities: framework-free dataclasses."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from backend.domain.value_objects import Role, UserId


@dataclass(slots=True)
class User:
    id: UserId
    email: str
    hashed_password: str
    role: Role
    is_active: bool
    created_at: datetime
