"""Health endpoint schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthStatus(BaseModel):
    status: Literal["ok"] = "ok"


class ComponentStatus(BaseModel):
    name: str
    ok: bool
    detail: str = ""


class ReadinessStatus(BaseModel):
    status: Literal["ready", "not_ready"]
    components: list[ComponentStatus] = Field(default_factory=list)
