"""Shared test doubles (no Redis, Celery, torch, FFmpeg or network)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from PIL import Image

from backend.application.ports import (
    ComponentHealth,
    FrameExtraction,
    ProgressCallback,
    ProgressEvent,
    VideoMetadata,
)
from backend.core.config import Settings
from backend.domain.entities import Job, User, Video
from backend.domain.exceptions import DuplicateResourceError
from backend.domain.value_objects import JobId, ModelName, UserId, VideoId, VideoStatus


def make_settings(**overrides: Any) -> Settings:
    """Build isolated test Settings (ignores any local .env, no GPU/Redis needed)."""
    values: dict[str, Any] = {
        "_env_file": None,
        "llm_adapter": "fake",
        "model_mode": "mock",
        "db_url": "sqlite+pysqlite:///:memory:",
    }
    values.update(overrides)
    return Settings(**values)


class FakeHealth:
    """In-memory HealthPort for unit tests."""

    def __init__(self) -> None:
        self.results: dict[str, ComponentHealth] = {
            name: ComponentHealth(name, True, "fake")
            for name in ("db", "redis", "llm", "gpu", "ffmpeg")
        }
        self.closed = False

    async def check_db(self) -> ComponentHealth:
        return self.results["db"]

    async def check_redis(self) -> ComponentHealth:
        return self.results["redis"]

    async def check_llm(self) -> ComponentHealth:
        return self.results["llm"]

    async def check_gpu(self) -> ComponentHealth:
        return self.results["gpu"]

    async def check_ffmpeg(self) -> ComponentHealth:
        return self.results["ffmpeg"]

    def close(self) -> None:
        self.closed = True


class FakeProbe:
    """In-memory ProbePort: returns configurable metadata, records probed paths."""

    def __init__(self) -> None:
        self.metadata = VideoMetadata(
            width=640, height=360, duration_seconds=10.0, fps=30.0, codec="h264"
        )
        self.calls: list[Path] = []
        self.error: Exception | None = None

    async def probe(self, path: Path) -> VideoMetadata:
        self.calls.append(path)
        if self.error is not None:
            raise self.error
        return self.metadata


class FakeUserRepository:
    """In-memory UserRepositoryPort."""

    def __init__(self) -> None:
        self.users: dict[UserId, User] = {}

    async def get_by_id(self, user_id: UserId) -> User | None:
        return self.users.get(user_id)

    async def get_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        return next((user for user in self.users.values() if user.email == normalized), None)

    async def add(self, user: User) -> User:
        if await self.get_by_email(user.email) is not None:
            raise DuplicateResourceError(f"A user with email {user.email} already exists")
        self.users[user.id] = user
        return user


class FakeVideoRepository:
    """In-memory VideoRepositoryPort."""

    def __init__(self) -> None:
        self.videos: dict[VideoId, Video] = {}

    async def add(self, video: Video) -> Video:
        if await self.get_by_sha256(video.sha256) is not None:
            raise DuplicateResourceError(f"A video with sha256 {video.sha256} already exists")
        self.videos[video.id] = video
        return video

    async def get_by_id(self, video_id: VideoId) -> Video | None:
        return self.videos.get(video_id)

    async def get_by_sha256(self, sha256: str) -> Video | None:
        return next((video for video in self.videos.values() if video.sha256 == sha256), None)

    async def list(
        self,
        *,
        owner_id: UserId | None = None,
        status: VideoStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Video]:
        videos = list(self.videos.values())
        if owner_id is not None:
            videos = [video for video in videos if video.owner_id == owner_id]
        if status is not None:
            videos = [video for video in videos if video.status is status]
        return videos[offset : offset + limit]

    async def count(
        self, *, owner_id: UserId | None = None, status: VideoStatus | None = None
    ) -> int:
        return len(await self.list(owner_id=owner_id, status=status, limit=10_000, offset=0))

    async def update(self, video: Video) -> Video:
        self.videos[video.id] = video
        return video


class FakeJobRepository:
    """In-memory JobRepositoryPort with the unique (video, model, config_hash) triple."""

    def __init__(self) -> None:
        self.jobs: dict[JobId, Job] = {}

    async def add(self, job: Job) -> Job:
        existing = await self.get_by_triple(job.video_id, job.model_name, job.config_hash)
        if existing is not None:
            raise DuplicateResourceError(
                "A job with the same (video_id, model_name, config_hash) already exists"
            )
        self.jobs[job.id] = job
        return job

    async def get_by_id(self, job_id: JobId) -> Job | None:
        return self.jobs.get(job_id)

    async def get_by_triple(
        self, video_id: VideoId, model_name: ModelName, config_hash: str
    ) -> Job | None:
        return next(
            (
                job
                for job in self.jobs.values()
                if (job.video_id, job.model_name, job.config_hash)
                == (video_id, model_name, config_hash)
            ),
            None,
        )

    async def list_by_video(self, video_id: VideoId) -> list[Job]:
        return [job for job in self.jobs.values() if job.video_id == video_id]

    async def update(self, job: Job) -> Job:
        self.jobs[job.id] = job
        return job


class FakeJobQueue:
    """In-memory JobQueuePort: records what would have been sent to Celery."""

    def __init__(self) -> None:
        self.enqueued: list[JobId] = []

    def enqueue_enhancement(self, job_id: JobId) -> None:
        self.enqueued.append(job_id)


class FakeProgressBus:
    """In-memory ProgressBusPort: pre-queued events are replayed on subscribe."""

    def __init__(self) -> None:
        self.published: list[ProgressEvent] = []
        self.queued: dict[str, list[ProgressEvent]] = {}
        self.closed = False

    async def publish(self, job_id: JobId, event: ProgressEvent) -> None:
        self.published.append(event)
        self.queued.setdefault(str(job_id), []).append(event)

    async def subscribe(self, job_id: JobId) -> AsyncIterator[ProgressEvent]:
        for event in list(self.queued.get(str(job_id), [])):
            yield event

    def close(self) -> None:
        self.closed = True


class FakeVideoIO:
    """In-memory VideoIOPort: writes real PNG frames and a magic-byte-valid mp4 output."""

    def __init__(self, frame_count: int = 4, frame_size: tuple[int, int] = (64, 36)) -> None:
        self.frame_count = frame_count
        self.frame_size = frame_size
        self.extracted_from: list[Path] = []
        self.reassembled_to: list[Path] = []

    async def extract_frames(self, video_path: Path, frames_dir: Path) -> FrameExtraction:
        frames_dir.mkdir(parents=True, exist_ok=True)
        for index in range(1, self.frame_count + 1):
            image = Image.new("RGB", self.frame_size, (index * 20 % 255, 10, 10))
            image.save(frames_dir / f"frame_{index:08d}.png")
        self.extracted_from.append(video_path)
        return FrameExtraction(frame_count=self.frame_count)

    async def reassemble(
        self,
        frames_dir: Path,
        output_path: Path,
        *,
        fps: float,
        audio_source: Path | None = None,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64)
        self.reassembled_to.append(output_path)
        return output_path


class ExplodingModelAdapter:
    """ModelAdapterPort that raises a configured error during inference."""

    name = ModelName("real_esrgan")
    scale = 4

    def __init__(self, error: Exception) -> None:
        self.error = error
        self.unloaded = False

    @property
    def is_loaded(self) -> bool:
        return True

    async def load(self) -> None:
        return None

    async def unload(self) -> None:
        self.unloaded = True

    def enhance_frames(
        self, frames_dir: Path, output_dir: Path, on_progress: ProgressCallback
    ) -> int:
        raise self.error


class FakeRefreshBlacklist:
    """In-memory RefreshTokenBlacklistPort."""

    def __init__(self) -> None:
        self.revoked: dict[str, int] = {}
        self.closed = False

    async def blacklist(self, jti: str, ttl_seconds: int) -> None:
        self.revoked[jti] = ttl_seconds

    async def is_blacklisted(self, jti: str) -> bool:
        return jti in self.revoked

    def close(self) -> None:
        self.closed = True
