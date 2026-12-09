"""Builders for domain entities used across backend tests."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import uuid4

from backend.domain.entities import (
    AuditLog,
    ComparisonReport,
    EnhancementRun,
    Job,
    ModelProfile,
    User,
    Video,
)
from backend.domain.value_objects import (
    JobId,
    JobStatus,
    ModelName,
    Role,
    UserId,
    VideoId,
    VideoStatus,
)


def make_user(
    email: str = "user@example.com",
    *,
    role: Role = Role.VIEWER,
    active: bool = True,
) -> User:
    return User(
        id=UserId(uuid4()),
        email=email,
        hashed_password="not-a-real-hash",
        role=role,
        is_active=active,
        created_at=datetime.now(UTC),
    )


def make_video(
    *,
    owner_id: UserId | None = None,
    sha256: str | None = None,
    status: VideoStatus = VideoStatus.UPLOADED,
) -> Video:
    now = datetime.now(UTC)
    return Video(
        id=VideoId(uuid4()),
        owner_id=owner_id or UserId(uuid4()),
        filename="clip.mp4",
        sha256=sha256 or hashlib.sha256(uuid4().bytes).hexdigest(),
        size_bytes=1024,
        duration_seconds=10.5,
        width=640,
        height=360,
        fps=30.0,
        codec="h264",
        ext="mp4",
        storage_path=f"data/videos/{uuid4().hex}.mp4",
        status=status,
        created_at=now,
        updated_at=now,
    )


def make_job(
    *,
    video_id: VideoId | None = None,
    model_name: ModelName | None = None,
    config_hash: str = "config-hash",
    status: JobStatus = JobStatus.QUEUED,
) -> Job:
    return Job(
        id=JobId(uuid4()),
        video_id=video_id or VideoId(uuid4()),
        model_name=model_name or ModelName("real_esrgan"),
        config_json={"tile": 256, "fp16": True},
        config_hash=config_hash,
        status=status,
        progress=0.0,
        enqueued_at=datetime.now(UTC),
    )


def make_model_profile(name: ModelName | None = None) -> ModelProfile:
    model_name = name or ModelName("real_esrgan")
    return ModelProfile(
        id=uuid4(),
        name=model_name,
        scale_factor=4,
        default_tile_size=256,
        fp16=True,
        checkpoint_path=f"models/{model_name}.pth",
        checkpoint_sha256="0" * 64,
        notes="test profile",
    )


def make_enhancement_run(job_id: JobId | None = None) -> EnhancementRun:
    now = datetime.now(UTC)
    return EnhancementRun(
        id=uuid4(),
        job_id=job_id or JobId(uuid4()),
        input_width=640,
        input_height=360,
        output_width=2560,
        output_height=1440,
        frames_processed=300,
        started_at=now,
        finished_at=now,
    )


def make_comparison_report(
    source_video_id: VideoId | None = None,
    job_ids: list[JobId] | None = None,
) -> ComparisonReport:
    return ComparisonReport(
        id=uuid4(),
        source_video_id=source_video_id or VideoId(uuid4()),
        job_ids=job_ids or [JobId(uuid4()), JobId(uuid4())],
        created_at=datetime.now(UTC),
    )


def make_audit_log() -> AuditLog:
    return AuditLog(
        id=uuid4(),
        actor="admin@example.com",
        action="job.status_changed",
        entity="job",
        entity_id=uuid4(),
        request_id="req-test",
        timestamp=datetime.now(UTC),
        before={"status": "queued"},
        after={"status": "running"},
    )
