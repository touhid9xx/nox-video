"""EDVR-M x4 adapter: 5-frame sliding windows, tiling, VRAM guard.

Checkpoint: EDVR_M_woTSA_x4_SR_REDS (user-approved substitute for the spec's DF2K
checkpoint, which is not distributed at a deterministic URL). Runs FP32 only:
torchvision's deformable conv has no reliable half-precision path on Pascal.
"""

from __future__ import annotations

import gc
from pathlib import Path

import torch

from backend.application.ports import ProgressCallback, VramGuardPort
from backend.core.config import Settings
from backend.core.logging import get_logger
from backend.domain.exceptions import ModelLoadError, VideoIOError
from backend.domain.value_objects import ModelName
from backend.infrastructure.drivers.frame_ops import read_frame, write_frame
from backend.infrastructure.drivers.model_edvr.edvr_arch import EDVR

log = get_logger("vsr.model_edvr")

CHECKPOINT_FILENAME = "EDVR_M_woTSA_x4_SR_REDS_official-1edf645c.pth"
_TILE_PADDING = 8
_NUM_FRAME = 5


class EdvrAdapter:
    """Implements ModelAdapterPort. Inference only: `.eval()` + `torch.no_grad()`."""

    name = ModelName("edvr")
    scale = 4

    def __init__(self, settings: Settings, vram_guard: VramGuardPort, tile_size: int = 128) -> None:
        self._settings = settings
        self._vram_guard = vram_guard
        self._tile_size = tile_size
        self._model: EDVR | None = None
        self._device: torch.device | None = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    async def load(self) -> None:
        checkpoint_path = self._settings.model_dir / CHECKPOINT_FILENAME
        if not checkpoint_path.exists():
            raise ModelLoadError(
                f"Checkpoint not found: {checkpoint_path} (download it as pinned in models.lock)"
            )

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        if device.type == "cuda":
            device = torch.device(f"cuda:{self._settings.gpu_device_index}")

        model = EDVR(num_frame=_NUM_FRAME, with_tsa=False)
        checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        state = checkpoint.get("params_ema") or checkpoint.get("params") or checkpoint
        model.load_state_dict(state, strict=True)
        model.eval()
        for parameter in model.parameters():
            parameter.requires_grad_(False)

        self._model = model.to(device)
        self._device = device
        self._vram_guard.check()
        log.info(
            "model_loaded",
            model=str(self.name),
            device=str(device),
            fp16=False,
            tile_size=self._tile_size,
            num_frame=_NUM_FRAME,
            checkpoint=str(checkpoint_path),
        )

    async def unload(self) -> None:
        self._model = None
        self._device = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        log.info("model_unloaded", model=str(self.name))

    def enhance_frames(
        self, frames_dir: Path, output_dir: Path, on_progress: ProgressCallback
    ) -> int:
        model = self._model
        if model is None or self._device is None:
            raise ModelLoadError("Model is not loaded")

        frame_paths = sorted(frames_dir.glob("frame_*.png"))
        if not frame_paths:
            raise VideoIOError(f"No frames found in {frames_dir}")
        output_dir.mkdir(parents=True, exist_ok=True)

        total = len(frame_paths)
        center = _NUM_FRAME // 2
        with torch.no_grad():
            for index, frame_path in enumerate(frame_paths):
                window = [
                    frame_paths[min(max(index + offset, 0), total - 1)]
                    for offset in range(-center, center + 1)
                ]
                tensors = [read_frame(path, self._device, fp16=False) for path in window]
                stacked = torch.stack(tensors, dim=1)  # (1, T, 3, H, W)

                enhanced = self._temporal_tiled_forward(stacked)
                write_frame(enhanced, output_dir / frame_path.name)
                self._vram_guard.check()
                on_progress(index + 1, total)
        return total

    def _temporal_tiled_forward(self, stacked: torch.Tensor) -> torch.Tensor:
        model = self._model
        assert model is not None
        _, _, _, height, width = stacked.shape

        pad_h = (4 - height % 4) % 4
        pad_w = (4 - width % 4) % 4
        if pad_h or pad_w:
            # reflect padding is only implemented for <= 4D tensors: pad per frame plane.
            batch, num_frames, channels, _, _ = stacked.shape
            flat = stacked.reshape(batch * num_frames * channels, height, width)
            flat = torch.nn.functional.pad(flat, (0, pad_w, 0, pad_h), mode="reflect")
            stacked = flat.reshape(batch, num_frames, channels, height + pad_h, width + pad_w)
        padded_h, padded_w = stacked.shape[3], stacked.shape[4]

        scale = self.scale
        output = torch.zeros(
            (1, 3, padded_h * scale, padded_w * scale),
            dtype=stacked.dtype,
            device=stacked.device,
        )
        tile = self._tile_size
        for y in range(0, padded_h, tile):
            for x in range(0, padded_w, tile):
                y0 = max(0, y - _TILE_PADDING)
                y1 = min(padded_h, y + tile + _TILE_PADDING)
                x0 = max(0, x - _TILE_PADDING)
                x1 = min(padded_w, x + tile + _TILE_PADDING)

                self._vram_guard.check()
                enhanced = model(stacked[:, :, :, y0:y1, x0:x1])

                top = (y - y0) * scale
                left = (x - x0) * scale
                region_height = min(tile, padded_h - y) * scale
                region_width = min(tile, padded_w - x) * scale
                output[
                    :,
                    :,
                    y * scale : y * scale + region_height,
                    x * scale : x * scale + region_width,
                ] = enhanced[:, :, top : top + region_height, left : left + region_width]

        return output[:, :, : height * scale, : width * scale]
