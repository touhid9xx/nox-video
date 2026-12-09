"""SwinIR-L x4 adapter: official weights, tiling, FP16 toggle, VRAM guard."""

from __future__ import annotations

import gc
from pathlib import Path

import torch

from backend.application.ports import ProgressCallback, VramGuardPort
from backend.core.config import Settings
from backend.core.logging import get_logger
from backend.domain.exceptions import ModelLoadError, VideoIOError
from backend.domain.value_objects import ModelName
from backend.infrastructure.drivers.frame_ops import read_frame, tiled_forward, write_frame
from backend.infrastructure.drivers.model_swinir.swinir_arch import SwinIR

log = get_logger("vsr.model_swinir")

CHECKPOINT_FILENAME = "003_realSR_BSRGAN_DFOWMFC_s64w8_SwinIR-L_x4_GAN.pth"
_TILE_PADDING = 16


def build_swinir_large() -> SwinIR:
    """Architecture of the official real-world x4 GAN checkpoint (SwinIR-L)."""
    return SwinIR(
        img_size=64,
        in_chans=3,
        embed_dim=240,
        depths=[6, 6, 6, 6, 6, 6, 6, 6, 6],
        num_heads=[8, 8, 8, 8, 8, 8, 8, 8, 8],
        window_size=8,
        mlp_ratio=2,
        upscale=4,
        img_range=1.0,
        upsampler="nearest+conv",
        resi_connection="3conv",
    )


class SwinIRAdapter:
    """Implements ModelAdapterPort. Inference only: `.eval()` + `torch.no_grad()`."""

    name = ModelName("swinir")
    scale = 4

    def __init__(self, settings: Settings, vram_guard: VramGuardPort, tile_size: int = 128) -> None:
        self._settings = settings
        self._vram_guard = vram_guard
        self._tile_size = tile_size
        self._fp16 = settings.model_default_fp16
        self._model: SwinIR | None = None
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

        model = build_swinir_large()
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
                tensor = read_frame(frame_path, self._device, fp16=self._fp16)
                enhanced = tiled_forward(
                    tensor,
                    model,
                    scale=self.scale,
                    tile_size=self._tile_size,
                    padding=_TILE_PADDING,
                    before_tile=lambda: self._vram_guard.check(),
                )
                write_frame(enhanced, output_dir / frame_path.name)
                self._vram_guard.check()
                on_progress(index, total)
        return total
