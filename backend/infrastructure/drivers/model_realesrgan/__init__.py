"""Real-ESRGAN x4 adapter: official RRDBNet weights, tiling, FP16 toggle, VRAM guard."""

from __future__ import annotations

import gc
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from backend.application.ports import ProgressCallback, VramGuardPort
from backend.core.config import Settings
from backend.core.logging import get_logger
from backend.domain.exceptions import ModelLoadError, VideoIOError
from backend.domain.value_objects import ModelName
from backend.infrastructure.drivers.model_realesrgan.rrdbnet import RRDBNet

log = get_logger("vsr.model_realesrgan")

CHECKPOINT_FILENAME = "RealESRGAN_x4plus.pth"
_OUTPUT_SCALE = 4
_TILE_PADDING = 10


class RealEsrganAdapter:
    """Implements ModelAdapterPort. Inference only: `.eval()` + `torch.no_grad()`."""

    name = ModelName("real_esrgan")
    scale = _OUTPUT_SCALE

    def __init__(self, settings: Settings, vram_guard: VramGuardPort) -> None:
        self._settings = settings
        self._vram_guard = vram_guard
        self._tile_size = settings.model_default_tile_size
        self._fp16 = settings.model_default_fp16
        self._model: RRDBNet | None = None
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

        model = RRDBNet(
            num_in_ch=3, num_out_ch=3, scale=self.scale, num_feat=64, num_block=23, num_grow_ch=32
        )
        checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        state = checkpoint.get("params_ema") or checkpoint.get("params")
        if state is None:
            raise ModelLoadError(f"Checkpoint {checkpoint_path} has no params/params_ema")
        model.load_state_dict(state, strict=True)
        model.eval()
        for parameter in model.parameters():
            parameter.requires_grad_(False)
        if self._fp16 and device.type == "cuda":
            model.half()

        self._model = model.to(device)
        self._device = device
        self._vram_guard.check()
        log.info(
            "model_loaded",
            model=str(self.name),
            device=str(device),
            fp16=self._fp16,
            tile_size=self._tile_size,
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
        with torch.no_grad():
            for index, frame_path in enumerate(frame_paths, start=1):
                self._vram_guard.check()
                tensor = self._read_frame(frame_path)
                enhanced = self._tiled_infer(tensor)
                self._write_frame(enhanced, output_dir / frame_path.name)
                self._vram_guard.check()
                on_progress(index, total)
        return total

    def _read_frame(self, path: Path) -> torch.Tensor:
        assert self._device is not None
        with Image.open(path) as image:
            array = np.asarray(image.convert("RGB"), dtype=np.float32) / 255.0
        tensor = torch.from_numpy(array).permute(2, 0, 1).unsqueeze(0)
        if self._fp16:
            tensor = tensor.half()
        return tensor.to(self._device)

    def _write_frame(self, tensor: torch.Tensor, path: Path) -> None:
        array = (
            tensor.clamp(0, 1)
            .float()
            .squeeze(0)
            .mul(255)
            .round()
            .byte()
            .permute(1, 2, 0)
            .cpu()
            .numpy()
        )
        Image.fromarray(array).save(path)

    def _tiled_infer(self, tensor: torch.Tensor) -> torch.Tensor:
        model = self._model
        assert model is not None
        _, _, height, width = tensor.shape
        tile = self._tile_size
        if tile <= 0 or (height <= tile and width <= tile):
            direct: torch.Tensor = model(tensor)
            return direct

        scale = self.scale
        output = torch.zeros(
            (1, 3, height * scale, width * scale),
            dtype=tensor.dtype,
            device=tensor.device,
        )
        for y in range(0, height, tile):
            for x in range(0, width, tile):
                y0 = max(0, y - _TILE_PADDING)
                y1 = min(height, y + tile + _TILE_PADDING)
                x0 = max(0, x - _TILE_PADDING)
                x1 = min(width, x + tile + _TILE_PADDING)

                self._vram_guard.check()
                enhanced = model(tensor[:, :, y0:y1, x0:x1])

                top = (y - y0) * scale
                left = (x - x0) * scale
                region_height = min(tile, height - y) * scale
                region_width = min(tile, width - x) * scale
                output[
                    :,
                    :,
                    y * scale : y * scale + region_height,
                    x * scale : x * scale + region_width,
                ] = enhanced[:, :, top : top + region_height, left : left + region_width]
        return output
