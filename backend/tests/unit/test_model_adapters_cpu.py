"""CPU-only adapter tests with a stand-in upscaler (no checkpoint, no GPU)."""

from __future__ import annotations

from pathlib import Path

import pytest
import torch
from PIL import Image
from torch import nn
from torch.nn import functional as F

from backend.infrastructure.drivers.model_edvr import EdvrAdapter
from backend.infrastructure.drivers.model_realesrgan import RealEsrganAdapter
from backend.infrastructure.drivers.model_swinir import SwinIRAdapter
from backend.infrastructure.external.vram_guard import NvmlVramGuard
from backend.tests.fakes import make_settings

FRAME_SIZE = (33, 25)  # odd on purpose: exercises edge clipping


class _FakeUpscaler(nn.Module):
    """4x nearest-neighbour stand-in for a single-image model."""

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return F.interpolate(x, scale_factor=4, mode="nearest")


class _FakeTemporalUpscaler(nn.Module):
    """4x stand-in for EDVR: (1, T, 3, H, W) -> (1, 3, 4H, 4W) from the center frame."""

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        center = x[:, x.shape[1] // 2]
        return F.interpolate(center, scale_factor=4, mode="nearest")


def _write_frames(directory: Path, count: int = 3) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for index in range(1, count + 1):
        Image.new("RGB", FRAME_SIZE, (index * 30, 10, 10)).save(
            directory / f"frame_{index:08d}.png"
        )


def _guard() -> NvmlVramGuard:
    return NvmlVramGuard(limit_mb=5900)


@pytest.mark.parametrize("adapter_name", ["real_esrgan", "swinir"])
def test_image_adapter_enhances_all_frames_with_tiling(adapter_name: str, tmp_path: Path) -> None:
    settings = make_settings(model_default_tile_size=8)
    adapter: RealEsrganAdapter | SwinIRAdapter
    if adapter_name == "real_esrgan":
        adapter = RealEsrganAdapter(settings, _guard())
    else:
        adapter = SwinIRAdapter(settings, _guard(), tile_size=8)
    adapter._model = _FakeUpscaler()  # type: ignore[assignment]
    adapter._device = torch.device("cpu")

    frames_dir = tmp_path / "frames"
    enhanced_dir = tmp_path / "enhanced"
    _write_frames(frames_dir)

    processed = adapter.enhance_frames(frames_dir, enhanced_dir, lambda _p, _t: None)

    assert processed == 3
    for index in range(1, 4):
        with Image.open(enhanced_dir / f"frame_{index:08d}.png") as image:
            assert image.size == (FRAME_SIZE[0] * 4, FRAME_SIZE[1] * 4)


def test_edvr_adapter_enhances_with_temporal_windows(tmp_path: Path) -> None:
    adapter = EdvrAdapter(make_settings(), _guard(), tile_size=8)
    adapter._model = _FakeTemporalUpscaler()  # type: ignore[assignment]
    adapter._device = torch.device("cpu")

    frames_dir = tmp_path / "frames"
    enhanced_dir = tmp_path / "enhanced"
    _write_frames(frames_dir)

    progress: list[tuple[int, int]] = []
    processed = adapter.enhance_frames(
        frames_dir, enhanced_dir, lambda p, t: progress.append((p, t))
    )

    assert processed == 3
    assert progress == [(1, 3), (2, 3), (3, 3)]
    with Image.open(enhanced_dir / "frame_00000002.png") as image:
        # 25 px height is padded to 28 (multiple of 4) then cropped back to 25 * 4.
        assert image.size == (FRAME_SIZE[0] * 4, FRAME_SIZE[1] * 4)
