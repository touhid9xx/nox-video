"""FFmpeg frame extraction and reassembly (H.264 / yuv420p output)."""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

from backend.application.ports import FrameExtraction
from backend.core.config import Settings
from backend.domain.exceptions import VideoIOError

_FRAME_PATTERN = "frame_%08d.png"


class FfmpegVideoIO:
    """Implements VideoIOPort by shelling out to ffmpeg (on PATH)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def extract_frames(self, video_path: Path, frames_dir: Path) -> FrameExtraction:
        return await asyncio.to_thread(self._extract_sync, video_path, frames_dir)

    async def reassemble(
        self,
        frames_dir: Path,
        output_path: Path,
        *,
        fps: float,
        audio_source: Path | None = None,
    ) -> Path:
        return await asyncio.to_thread(
            self._reassemble_sync, frames_dir, output_path, fps, audio_source
        )

    def _run(self, command: list[str]) -> None:
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self._settings.video_ffmpeg_timeout_seconds,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise VideoIOError(f"ffmpeg could not run: {exc}") from exc
        if completed.returncode != 0:
            raise VideoIOError(
                f"ffmpeg failed ({completed.returncode}): {completed.stderr.strip()[:500]}"
            )

    def _extract_sync(self, video_path: Path, frames_dir: Path) -> FrameExtraction:
        if not video_path.exists():
            raise VideoIOError(f"Video file not found: {video_path}")
        frames_dir.mkdir(parents=True, exist_ok=True)
        for stale in frames_dir.glob("frame_*.png"):
            stale.unlink()

        self._run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(video_path),
                "-qscale:v",
                "1",
                str(frames_dir / _FRAME_PATTERN),
            ]
        )
        frame_count = len(list(frames_dir.glob("frame_*.png")))
        if frame_count == 0:
            raise VideoIOError("ffmpeg produced no frames")
        return FrameExtraction(frame_count=frame_count)

    def _reassemble_sync(
        self,
        frames_dir: Path,
        output_path: Path,
        fps: float,
        audio_source: Path | None,
    ) -> Path:
        if not list(frames_dir.glob("frame_*.png")):
            raise VideoIOError(f"No enhanced frames in {frames_dir}")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        command = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-framerate",
            f"{fps:.6f}",
            "-start_number",
            "1",
            "-i",
            str(frames_dir / _FRAME_PATTERN),
        ]
        if audio_source is not None and audio_source.exists():
            command += [
                "-i",
                str(audio_source),
                "-map",
                "0:v:0",
                "-map",
                "1:a?",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
            ]
        command += [
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "18",
            "-preset",
            "veryfast",
            str(output_path),
        ]
        self._run(command)

        if not output_path.exists() or output_path.stat().st_size == 0:
            raise VideoIOError(f"ffmpeg did not produce {output_path}")
        return output_path
