"""Dashboard API schemas."""

from __future__ import annotations

from pydantic import BaseModel


class KpiResponse(BaseModel):
    videos_total: int
    jobs_completed: int
    avg_latency_seconds: float
    avg_psnr: float
    top_model_by_psnr: str | None
