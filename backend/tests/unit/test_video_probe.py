"""ffprobe adapter: JSON parsing, fps fractions, and failure mapping."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.domain.exceptions import VideoIOError
from backend.infrastructure.drivers.video_probe_ffprobe import FfprobeVideoProbe, _parse_fps
from backend.tests.fakes import make_settings


def _payload(
    *,
    width: object = 1280,
    height: object = 720,
    duration: str = "12.5",
    fps: str = "30000/1001",
    codec: str = "h264",
    with_video: bool = True,
) -> dict[str, object]:
    streams: list[dict[str, object]] = [{"codec_type": "audio", "codec_name": "aac"}]
    if with_video:
        streams.append(
            {
                "codec_type": "video",
                "codec_name": codec,
                "width": width,
                "height": height,
                "avg_frame_rate": fps,
            }
        )
    return {"streams": streams, "format": {"duration": duration}}


def _completed(
    payload: dict[str, object] | None = None,
    *,
    returncode: int = 0,
    stdout: str | None = None,
    stderr: str = "",
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        args=["ffprobe"],
        returncode=returncode,
        stdout=stdout if stdout is not None else json.dumps(payload or {}),
        stderr=stderr,
    )


def _probe() -> FfprobeVideoProbe:
    return FfprobeVideoProbe(make_settings())


def test_parse_fps() -> None:
    assert _parse_fps("30000/1001") == pytest.approx(29.97, rel=1e-3)
    assert _parse_fps("30") == 30.0
    assert _parse_fps("") == 0.0
    assert _parse_fps("0/0") == 0.0
    assert _parse_fps("nope") == 0.0


async def test_probe_parses_ffprobe_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"data")
    with patch("subprocess.run", return_value=_completed(_payload())):
        metadata = await _probe().probe(clip)

    assert metadata.width == 1280
    assert metadata.height == 720
    assert metadata.duration_seconds == 12.5
    assert metadata.fps == pytest.approx(29.97, rel=1e-3)
    assert metadata.codec == "h264"


async def test_probe_raises_when_file_missing(tmp_path: Path) -> None:
    with pytest.raises(VideoIOError, match="not found"):
        await _probe().probe(tmp_path / "missing.mp4")


async def test_probe_raises_on_nonzero_exit(tmp_path: Path) -> None:
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"data")
    with (
        patch("subprocess.run", return_value=_completed(returncode=1, stderr="boom")),
        pytest.raises(VideoIOError, match="ffprobe failed"),
    ):
        await _probe().probe(clip)


async def test_probe_raises_on_invalid_json(tmp_path: Path) -> None:
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"data")
    with (
        patch("subprocess.run", return_value=_completed(stdout="not json")),
        pytest.raises(VideoIOError, match="invalid JSON"),
    ):
        await _probe().probe(clip)


async def test_probe_raises_without_video_stream(tmp_path: Path) -> None:
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"data")
    with (
        patch("subprocess.run", return_value=_completed(_payload(with_video=False))),
        pytest.raises(VideoIOError, match="No video stream"),
    ):
        await _probe().probe(clip)


async def test_probe_raises_on_incomplete_metadata(tmp_path: Path) -> None:
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"data")
    with (
        patch("subprocess.run", return_value=_completed(_payload(width=0))),
        pytest.raises(VideoIOError, match="Incomplete"),
    ):
        await _probe().probe(clip)
