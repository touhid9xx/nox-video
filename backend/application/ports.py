"""Application ports (typing.Protocol). Adapters live in infrastructure/, wired in composition/."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.domain.entities import (
    AuditLog,
    ComparisonReport,
    EnhancementRun,
    Job,
    ModelProfile,
    User,
    Video,
)
from backend.domain.value_objects import JobId, ModelName, UserId, VideoId, VideoStatus

ProgressCallback = Callable[[int, int], None]


@dataclass(frozen=True, slots=True)
class ComponentHealth:
    """Health result for one infrastructure component (vendor-free DTO)."""

    name: str
    ok: bool
    detail: str = ""


class HealthPort(Protocol):
    """Readiness checks for the dependencies the API needs to serve traffic."""

    async def check_db(self) -> ComponentHealth: ...

    async def check_redis(self) -> ComponentHealth: ...

    async def check_llm(self) -> ComponentHealth: ...

    async def check_gpu(self) -> ComponentHealth: ...

    async def check_ffmpeg(self) -> ComponentHealth: ...

    def close(self) -> None: ...


class UserRepositoryPort(Protocol):
    async def get_by_id(self, user_id: UserId) -> User | None: ...

    async def get_by_email(self, email: str) -> User | None: ...

    async def add(self, user: User) -> User: ...


class VideoRepositoryPort(Protocol):
    async def add(self, video: Video) -> Video: ...

    async def get_by_id(self, video_id: VideoId) -> Video | None: ...

    async def get_by_sha256(self, sha256: str) -> Video | None: ...

    async def list(
        self,
        *,
        owner_id: UserId | None = None,
        status: VideoStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Video]: ...

    async def count(
        self, *, owner_id: UserId | None = None, status: VideoStatus | None = None
    ) -> int: ...

    async def update(self, video: Video) -> Video: ...


class JobRepositoryPort(Protocol):
    async def add(self, job: Job) -> Job: ...

    async def get_by_id(self, job_id: JobId) -> Job | None: ...

    async def get_by_triple(
        self, video_id: VideoId, model_name: ModelName, config_hash: str
    ) -> Job | None: ...

    async def list_by_video(self, video_id: VideoId) -> list[Job]: ...

    async def update(self, job: Job) -> Job: ...


class ModelProfileRepositoryPort(Protocol):
    async def upsert(self, profile: ModelProfile) -> ModelProfile: ...

    async def get_by_name(self, name: ModelName) -> ModelProfile | None: ...

    async def list_all(self) -> list[ModelProfile]: ...


class EnhancementRunRepositoryPort(Protocol):
    async def add(self, run: EnhancementRun) -> EnhancementRun: ...

    async def get_by_job(self, job_id: JobId) -> EnhancementRun | None: ...


class ComparisonReportRepositoryPort(Protocol):
    async def add(self, report: ComparisonReport) -> ComparisonReport: ...

    async def get_by_id(self, report_id: UUID) -> ComparisonReport | None: ...

    async def list_recent(self, limit: int = 20) -> list[ComparisonReport]: ...


class AuditLogRepositoryPort(Protocol):
    async def add(self, entry: AuditLog) -> AuditLog: ...

    async def list_recent(self, limit: int = 100) -> list[AuditLog]: ...


@dataclass(frozen=True, slots=True)
class IncomingVideo:
    """Vendor-neutral upload DTO (no FastAPI UploadFile in the application layer)."""

    filename: str
    content_type: str
    stream: BinaryIO


@dataclass(frozen=True, slots=True)
class StoredVideo:
    sha256: str
    size_bytes: int
    path: Path
    ext: str


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    width: int
    height: int
    duration_seconds: float
    fps: float
    codec: str


class StoragePort(Protocol):
    async def store(self, incoming: IncomingVideo) -> StoredVideo: ...

    async def delete(self, path: Path) -> None: ...


class ProbePort(Protocol):
    async def probe(self, path: Path) -> VideoMetadata: ...


class JobQueuePort(Protocol):
    """Hand a job id to the worker queue (Celery/Redis in production)."""

    def enqueue_enhancement(self, job_id: JobId) -> None: ...


@dataclass(frozen=True, slots=True)
class ProgressEvent:
    """Vendor-neutral progress payload (SSE data)."""

    event: str  # status | progress | done | error | heartbeat
    job_id: str
    status: str | None = None
    progress: float | None = None
    message: str | None = None
    vram_peak_mb: int | None = None


class ProgressBusPort(Protocol):
    """Pub/sub for live job progress (Redis channel vsr:stream:<job_id>)."""

    async def publish(self, job_id: JobId, event: ProgressEvent) -> None: ...

    def subscribe(self, job_id: JobId) -> AsyncIterator[ProgressEvent]: ...

    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class FrameExtraction:
    frame_count: int


@dataclass(frozen=True, slots=True)
class QualityMetrics:
    psnr: float
    ssim: float


@dataclass(frozen=True, slots=True)
class KpiSnapshot:
    """Aggregated dashboard KPIs (vendor-free numbers)."""

    videos_total: int
    jobs_completed: int
    avg_latency_seconds: float
    avg_psnr: float
    top_model_by_psnr: str | None


class QualityMetricsPort(Protocol):
    """PSNR/SSIM of enhanced frames against a bicubic reference of the source."""

    def compute(
        self,
        source_frames_dir: Path,
        enhanced_frames_dir: Path,
        *,
        scale: int,
        model_name: ModelName,
        sample_limit: int = 5,
    ) -> QualityMetrics: ...


class KpiRepositoryPort(Protocol):
    """Aggregate reads for the dashboard (one adapter owns the SQL)."""

    async def snapshot(self) -> KpiSnapshot: ...


class VideoIOPort(Protocol):
    """Frame extraction / reassembly (FFmpeg in production, a fake in tests)."""

    async def extract_frames(self, video_path: Path, frames_dir: Path) -> FrameExtraction: ...

    async def reassemble(
        self,
        frames_dir: Path,
        output_path: Path,
        *,
        fps: float,
        audio_source: Path | None = None,
    ) -> Path: ...


class ModelAdapterPort(Protocol):
    """One upscaling model. Frames are file-based so tensors never leave infrastructure."""

    name: ModelName
    scale: int

    @property
    def is_loaded(self) -> bool: ...

    async def load(self) -> None: ...

    async def unload(self) -> None: ...

    def enhance_frames(
        self, frames_dir: Path, output_dir: Path, on_progress: ProgressCallback
    ) -> int: ...


class ModelRegistryPort(Protocol):
    """Lazy-loading model cache with idle auto-unload."""

    async def get_or_load(self, name: ModelName) -> ModelAdapterPort: ...

    def mark_used(self, name: ModelName) -> None: ...

    async def unload(self, name: ModelName) -> None: ...

    async def unload_idle(self) -> list[ModelName]: ...

    def start_idle_monitor(self) -> None: ...

    def stop_idle_monitor(self) -> None: ...


class VramGuardPort(Protocol):
    """Hard VRAM ceiling: aborts with VRAMLimitError when the limit is reached."""

    def check(self) -> int: ...

    def reset_peak(self) -> None: ...

    @property
    def peak_mb(self) -> int: ...


@dataclass(frozen=True, slots=True)
class VideoCharacteristics:
    """Vendor-neutral input for the advisory model selector."""

    width: int
    height: int
    duration_seconds: float
    fps: float
    codec: str
    motion_estimate: str | None = None


class ModelSuggestion(BaseModel):
    """Validated LLM advisory output. Never dispatched without passing this schema."""

    model_config = ConfigDict(extra="forbid")

    model: Literal["real_esrgan", "edvr", "swinir"]
    tile: int = Field(ge=64, le=512)
    fp16: bool
    reason: str = Field(min_length=1, max_length=500)


class LlmPort(Protocol):
    """Advisory LLM (model selection). Never touches frames, FFmpeg or files."""

    async def suggest_model(self, characteristics: VideoCharacteristics) -> ModelSuggestion: ...

    async def aclose(self) -> None: ...


class RefreshTokenBlacklistPort(Protocol):
    """Revoked refresh-token JTIs (Redis-backed in production, in-memory in unit tests)."""

    async def blacklist(self, jti: str, ttl_seconds: int) -> None: ...

    async def is_blacklisted(self, jti: str) -> bool: ...

    def close(self) -> None: ...
