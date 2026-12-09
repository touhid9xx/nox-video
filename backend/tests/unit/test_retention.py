"""Retention: old soft-deleted video files are purged, stale temp dirs removed."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.composition.container import Container
from backend.core.paths import build_paths
from backend.domain.value_objects import VideoStatus
from backend.infrastructure.external.retention import RetentionService
from backend.tests.factories import make_video


async def test_purge_soft_deleted_videos_after_retention(
    container: Container, tmp_path: Path
) -> None:
    old_file = tmp_path / "old.mp4"
    old_file.write_bytes(b"old")
    old_video = await container.video_repo.add(make_video(status=VideoStatus.DELETED))
    old_video.storage_path = str(old_file)
    old_video.updated_at = datetime.now(UTC) - timedelta(days=31)
    await container.video_repo.update(old_video)

    recent_file = tmp_path / "recent.mp4"
    recent_file.write_bytes(b"recent")
    recent_video = await container.video_repo.add(make_video(status=VideoStatus.DELETED))
    recent_video.storage_path = str(recent_file)
    recent_video.updated_at = datetime.now(UTC) - timedelta(days=2)
    await container.video_repo.update(recent_video)

    service = RetentionService(
        video_repo=container.video_repo,
        storage=container.storage,
        paths=build_paths(container.settings),
    )
    purged = await service.purge_soft_deleted_videos()

    assert purged == 1
    assert not old_file.exists()
    assert recent_file.exists()
    old_after = await container.video_repo.get_by_id(old_video.id)
    assert old_after is not None
    assert old_after.storage_path == ""  # row kept for audit, file purged


def test_clean_temp_dirs_removes_only_stale_directories(container: Container) -> None:
    paths = build_paths(container.settings)
    paths.tmp_root.mkdir(parents=True, exist_ok=True)
    old_dir = paths.tmp_root / "old-job"
    old_dir.mkdir()
    (old_dir / "frame_00000001.png").write_bytes(b"x")
    recent_dir = paths.tmp_root / "recent-job"
    recent_dir.mkdir()

    old_time = (datetime.now(UTC) - timedelta(hours=48)).timestamp()
    os.utime(old_dir, (old_time, old_time))

    service = RetentionService(
        video_repo=container.video_repo, storage=container.storage, paths=paths
    )
    removed = service.clean_temp_dirs()

    assert removed == 1
    assert not old_dir.exists()
    assert recent_dir.exists()
