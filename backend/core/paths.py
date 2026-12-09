"""Filesystem layout for storage, temp frame dirs and artifacts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from backend.core.config import Settings


@dataclass(frozen=True)
class AppPaths:
    storage_root: Path
    tmp_root: Path
    artifacts_root: Path
    models_root: Path

    def video_path(self, sha256: str, ext: str) -> Path:
        return self.storage_root / f"{sha256}.{ext.lstrip('.')}"

    def job_work_dir(self, job_id: str) -> Path:
        return self.tmp_root / job_id

    def frames_dir(self, job_id: str) -> Path:
        return self.job_work_dir(job_id) / "frames"

    def output_path(self, job_id: str) -> Path:
        return self.artifacts_root / f"{job_id}.mp4"


def build_paths(settings: Settings) -> AppPaths:
    return AppPaths(
        storage_root=settings.video_storage_root,
        tmp_root=settings.video_tmp_root,
        artifacts_root=settings.video_artifacts_root,
        models_root=settings.model_dir,
    )


def ensure_directories(paths: AppPaths) -> None:
    for directory in (paths.storage_root, paths.tmp_root, paths.artifacts_root, paths.models_root):
        directory.mkdir(parents=True, exist_ok=True)
