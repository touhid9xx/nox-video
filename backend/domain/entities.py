"""Domain entities: framework-free dataclasses."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from backend.domain.value_objects import (
    JobId,
    JobStatus,
    ModelName,
    Role,
    UserId,
    VideoId,
    VideoStatus,
)


@dataclass(slots=True)
class User:
    id: UserId
    email: str
    hashed_password: str
    role: Role
    is_active: bool
    created_at: datetime


@dataclass(slots=True)
class Video:
    id: VideoId
    owner_id: UserId
    filename: str
    sha256: str
    size_bytes: int
    duration_seconds: float
    width: int
    height: int
    fps: float
    codec: str
    ext: str
    storage_path: str
    status: VideoStatus
    created_at: datetime
    updated_at: datetime


@dataclass(slots=True)
class ModelProfile:
    id: UUID
    name: ModelName
    scale_factor: int
    default_tile_size: int
    fp16: bool
    checkpoint_path: str
    checkpoint_sha256: str
    notes: str = ""


@dataclass(slots=True)
class Job:
    id: JobId
    video_id: VideoId
    model_name: ModelName
    config_json: dict[str, Any]
    config_hash: str
    status: JobStatus
    progress: float
    enqueued_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    output_video_id: VideoId | None = None
    error_message: str | None = None
    vram_peak_mb: int | None = None
    latency_seconds: float | None = None
    version: int = 1


@dataclass(slots=True)
class EnhancementRun:
    id: UUID
    job_id: JobId
    input_width: int
    input_height: int
    output_width: int
    output_height: int
    frames_processed: int
    started_at: datetime
    finished_at: datetime
    psnr: float | None = None
    ssim: float | None = None


@dataclass(slots=True)
class ComparisonReport:
    id: UUID
    source_video_id: VideoId
    job_ids: list[JobId]
    created_at: datetime
    summary_text: str | None = None
    prompt_version: str | None = None
    llm_model: str | None = None
    temperature: float | None = None


@dataclass(slots=True)
class AuditLog:
    id: UUID
    actor: str
    action: str
    entity: str
    entity_id: UUID
    request_id: str
    timestamp: datetime
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None
