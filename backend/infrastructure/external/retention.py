"""Retention: purge files of soft-deleted videos after 30 days and stale temp dirs."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from backend.application.ports import StoragePort, VideoRepositoryPort
from backend.core.paths import AppPaths
from backend.domain.value_objects import VideoStatus

DEFAULT_RETENTION_DAYS = 30
DEFAULT_TEMP_MAX_AGE_HOURS = 24


@dataclass
class RetentionService:
    """Invoked by ops (or a Celery beat entry) - there is no in-app scheduler by design."""

    video_repo: VideoRepositoryPort
    storage: StoragePort
    paths: AppPaths
    retention_days: int = DEFAULT_RETENTION_DAYS

    async def purge_soft_deleted_videos(self, now: datetime | None = None) -> int:
        current = now or datetime.now(UTC)
        deleted = await self.video_repo.list(status=VideoStatus.DELETED, limit=1000)
        purged = 0
        for video in deleted:
            if not video.storage_path:
                continue
            if (current - video.updated_at).days < self.retention_days:
                continue
            path = Path(video.storage_path)
            if path.exists():
                await self.storage.delete(path)
            video.storage_path = ""
            video.updated_at = current
            await self.video_repo.update(video)
            purged += 1
        return purged

    def clean_temp_dirs(
        self,
        now: datetime | None = None,
        max_age_hours: int = DEFAULT_TEMP_MAX_AGE_HOURS,
    ) -> int:
        current = now or datetime.now(UTC)
        if not self.paths.tmp_root.exists():
            return 0
        removed = 0
        for entry in self.paths.tmp_root.iterdir():
            if not entry.is_dir():
                continue
            modified = datetime.fromtimestamp(entry.stat().st_mtime, tz=UTC)
            if (current - modified).total_seconds() < max_age_hours * 3600:
                continue
            shutil.rmtree(entry, ignore_errors=True)
            removed += 1
        return removed
