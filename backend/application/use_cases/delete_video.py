"""Use case: soft-delete a video (files are purged by the retention job after 30 days)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from backend.application.ports import VideoRepositoryPort
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import VideoId, VideoStatus


@dataclass
class DeleteVideo:
    video_repo: VideoRepositoryPort

    async def execute(self, video_id: VideoId) -> None:
        video = await self.video_repo.get_by_id(video_id)
        if video is None:
            raise ResourceNotFoundError(f"Video {video_id} not found")
        if video.status is VideoStatus.DELETED:
            return
        video.status = VideoStatus.DELETED
        video.updated_at = datetime.now(UTC)
        await self.video_repo.update(video)
