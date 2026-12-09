"""Bicubic stand-in adapter for MODEL_MODE=mock (no torch, no checkpoint, no GPU)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PIL import Image

from backend.application.ports import ProgressCallback
from backend.domain.exceptions import ModelLoadError, VideoIOError
from backend.domain.value_objects import ModelName


def mock_model_factory(name: ModelName, scale: int = 4) -> Callable[[], MockBicubicAdapter]:
    """Typed factory used by composition (mypy cannot infer defaults in lambdas)."""
    return lambda: MockBicubicAdapter(name=name, scale=scale)


class MockBicubicAdapter:
    """Implements ModelAdapterPort by resizing frames with PIL bicubic resampling."""

    def __init__(self, name: ModelName, scale: int = 4) -> None:
        self.name = name
        self.scale = scale
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    async def load(self) -> None:
        self._loaded = True

    async def unload(self) -> None:
        self._loaded = False

    def enhance_frames(
        self, frames_dir: Path, output_dir: Path, on_progress: ProgressCallback
    ) -> int:
        if not self._loaded:
            raise ModelLoadError("Mock model is not loaded")
        frame_paths = sorted(frames_dir.glob("frame_*.png"))
        if not frame_paths:
            raise VideoIOError(f"No frames found in {frames_dir}")
        output_dir.mkdir(parents=True, exist_ok=True)

        total = len(frame_paths)
        for index, frame_path in enumerate(frame_paths, start=1):
            with Image.open(frame_path) as image:
                upscaled = image.convert("RGB").resize(
                    (image.width * self.scale, image.height * self.scale),
                    Image.Resampling.BICUBIC,
                )
            upscaled.save(output_dir / frame_path.name)
            on_progress(index, total)
        return total
