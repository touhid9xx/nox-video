"""Use case: probe a stored clip with ffprobe and persist its metadata."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from backend.application.ports import ProbePort, VideoRepositoryPort
from backend.domain.entities import Video
from backend.domain.exceptions import ResourceNotFoundError, ValidationError
from backend.domain.value_objects import VideoId, VideoStatus


@dataclass
class ProbeVideo:
    video_repo: VideoRepositoryPort
    probe: ProbePort
    max_duration_seconds: int

    async def execute(self, video_id: VideoId) -> Video:
        video = await self.video_repo.get_by_id(video_id)
        if video is None or video.status is VideoStatus.DELETED:
            raise ResourceNotFoundError(f"Video {video_id} not found")

        metadata = await self.probe.probe(Path(video.storage_path))
        if metadata.duration_seconds > self.max_duration_seconds:
            raise ValidationError(
                f"Video duration {metadata.duration_seconds:.1f}s exceeds the "
                f"{self.max_duration_seconds}s limit"
            )

        video.width = metadata.width
        video.height = metadata.height
        video.duration_seconds = metadata.duration_seconds
        video.fps = metadata.fps
        video.codec = metadata.codec
        video.status = VideoStatus.PROBED
        video.updated_at = datetime.now(UTC)
        return await self.video_repo.update(video)
