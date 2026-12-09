"""Comparison API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.domain.value_objects import JobStatus


class ModelMetricsResponse(BaseModel):
    """One row of the comparison chart/table (quality + cost per model)."""

    model_name: str
    job_id: UUID
    status: JobStatus
    psnr: float | None
    ssim: float | None
    vram_peak_mb: int | None
    latency_seconds: float | None


class CompareRequest(BaseModel):
    video_id: UUID
    model_names: list[str] = Field(min_length=1, max_length=8)
    config: dict[str, Any] = Field(default_factory=dict)


class ComparisonReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_video_id: UUID
    job_ids: list[UUID]
    summary_text: str | None
    prompt_version: str | None
    llm_model: str | None
    temperature: float | None
    created_at: datetime
