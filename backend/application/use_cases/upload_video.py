"""Use case: store an uploaded clip, dedup by SHA256, persist the video row."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from backend.application.ports import IncomingVideo, StoragePort, VideoRepositoryPort
from backend.domain.entities import Video
from backend.domain.exceptions import DuplicateResourceError
from backend.domain.value_objects import UserId, VideoId, VideoStatus


@dataclass
class UploadVideo:
    video_repo: VideoRepositoryPort
    storage: StoragePort

    async def execute(self, owner_id: UserId, incoming: IncomingVideo) -> Video:
        stored = await self.storage.store(incoming)

        existing = await self.video_repo.get_by_sha256(stored.sha256)
        if existing is not None:
            raise DuplicateResourceError(f"Video already exists with id {existing.id}")

        now = datetime.now(UTC)
        video = Video(
            id=VideoId(uuid4()),
            owner_id=owner_id,
            filename=incoming.filename,
            sha256=stored.sha256,
            size_bytes=stored.size_bytes,
            duration_seconds=0.0,
            width=0,
            height=0,
            fps=0.0,
            codec="",
            ext=stored.ext,
            storage_path=str(stored.path),
            status=VideoStatus.UPLOADED,
            created_at=now,
            updated_at=now,
        )
        return await self.video_repo.add(video)
