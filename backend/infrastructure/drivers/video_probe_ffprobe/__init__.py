"""ffprobe subprocess wrapper. The vendor JSON payload never leaves this adapter."""

from __future__ import annotations

import asyncio
import json
import subprocess
from pathlib import Path
from typing import Any

from backend.application.ports import VideoMetadata
from backend.core.config import Settings
from backend.domain.exceptions import VideoIOError


def _parse_fps(raw: str) -> float:
    if not raw:
        return 0.0
    if "/" in raw:
        numerator, _, denominator = raw.partition("/")
        try:
            num = float(numerator)
            den = float(denominator)
        except ValueError:
            return 0.0
        return num / den if den else 0.0
    try:
        return float(raw)
    except ValueError:
        return 0.0


class FfprobeVideoProbe:
    """Implements ProbePort by shelling out to ffprobe (on PATH)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def probe(self, path: Path) -> VideoMetadata:
        return await asyncio.to_thread(self._probe_sync, path)

    def _probe_sync(self, path: Path) -> VideoMetadata:
        if not path.exists():
            raise VideoIOError(f"Video file not found: {path}")

        command = [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self._settings.video_ffmpeg_timeout_seconds,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise VideoIOError(f"ffprobe could not run: {exc}") from exc

        if completed.returncode != 0:
            raise VideoIOError(
                f"ffprobe failed ({completed.returncode}): {completed.stderr.strip()[:500]}"
            )

        try:
            payload: dict[str, Any] = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise VideoIOError("ffprobe returned invalid JSON") from exc

        streams: list[dict[str, Any]] = payload.get("streams") or []
        video_stream = next(
            (stream for stream in streams if stream.get("codec_type") == "video"), None
        )
        if video_stream is None:
            raise VideoIOError("No video stream found")

        width = int(video_stream.get("width") or 0)
        height = int(video_stream.get("height") or 0)
        fps = _parse_fps(
            str(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate") or "")
        )
        codec = str(video_stream.get("codec_name") or "")
        format_info: dict[str, Any] = payload.get("format") or {}
        duration = float(video_stream.get("duration") or format_info.get("duration") or 0.0)

        if width <= 0 or height <= 0 or duration <= 0:
            raise VideoIOError("Incomplete video metadata from ffprobe")

        return VideoMetadata(
            width=width, height=height, duration_seconds=duration, fps=fps, codec=codec
        )
