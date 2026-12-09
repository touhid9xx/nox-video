"""Job API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.domain.value_objects import JobStatus


class JobCreateRequest(BaseModel):
    video_id: UUID
    model_name: str = Field(min_length=1, max_length=32)
    config: dict[str, Any] = Field(default_factory=dict)


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    video_id: UUID
    model_name: str
    config_json: dict[str, Any]
    config_hash: str
    status: JobStatus
    progress: float
    enqueued_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    output_video_id: UUID | None
    error_message: str | None
    vram_peak_mb: int | None
    latency_seconds: float | None
    version: int
