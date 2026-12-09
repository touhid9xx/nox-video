"""Use case: enqueue an enhancement job, idempotent on (video_id, model_name, config_hash)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from backend.application.ports import JobQueuePort, JobRepositoryPort, VideoRepositoryPort
from backend.domain.entities import Job
from backend.domain.exceptions import DuplicateResourceError, ResourceNotFoundError
from backend.domain.value_objects import JobId, JobStatus, ModelName, VideoId, VideoStatus


def compute_config_hash(config: dict[str, Any]) -> str:
    """Stable hash: key order and whitespace never change the job identity."""
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class EnqueueJob:
    job_repo: JobRepositoryPort
    video_repo: VideoRepositoryPort
    job_queue: JobQueuePort

    async def execute(
        self, video_id: VideoId, model_name: ModelName, config: dict[str, Any]
    ) -> Job:
        video = await self.video_repo.get_by_id(video_id)
        if video is None or video.status is VideoStatus.DELETED:
            raise ResourceNotFoundError(f"Video {video_id} not found")

        config_hash = compute_config_hash(config)
        existing = await self.job_repo.get_by_triple(video_id, model_name, config_hash)
        if existing is not None:
            return existing

        job = Job(
            id=JobId(uuid4()),
            video_id=video_id,
            model_name=model_name,
            config_json=config,
            config_hash=config_hash,
            status=JobStatus.QUEUED,
            progress=0.0,
            enqueued_at=datetime.now(UTC),
        )
        try:
            saved = await self.job_repo.add(job)
        except DuplicateResourceError:
            # Lost a race with a concurrent enqueue: return the winner, don't re-enqueue.
            winner = await self.job_repo.get_by_triple(video_id, model_name, config_hash)
            if winner is None:
                raise
            return winner

        self.job_queue.enqueue_enhancement(saved.id)
        return saved
