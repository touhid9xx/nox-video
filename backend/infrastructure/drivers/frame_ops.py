"""Shared frame <-> tensor helpers and spatial tiling for the model adapters."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import torch
from PIL import Image


def read_frame(path: Path, device: torch.device, *, fp16: bool) -> torch.Tensor:
    with Image.open(path) as image:
        array = np.asarray(image.convert("RGB"), dtype=np.float32) / 255.0
    tensor = torch.from_numpy(array).permute(2, 0, 1).unsqueeze(0)
    if fp16:
        tensor = tensor.half()
    return tensor.to(device)


def write_frame(tensor: torch.Tensor, path: Path) -> None:
    array = (
        tensor.clamp(0, 1).float().squeeze(0).mul(255).round().byte().permute(1, 2, 0).cpu().numpy()
    )
    Image.fromarray(array).save(path)


def tiled_forward(
    tensor: torch.Tensor,
    forward: Callable[[torch.Tensor], torch.Tensor],
    *,
    scale: int,
    tile_size: int,
    padding: int,
    before_tile: Callable[[], object] | None = None,
) -> torch.Tensor:
    """Run `forward` over overlapping tiles and stitch the scaled result."""
    _, _, height, width = tensor.shape
    if tile_size <= 0 or (height <= tile_size and width <= tile_size):
        return forward(tensor)

    output = torch.zeros(
        (1, 3, height * scale, width * scale), dtype=tensor.dtype, device=tensor.device
    )
    for y in range(0, height, tile_size):
        for x in range(0, width, tile_size):
            y0 = max(0, y - padding)
            y1 = min(height, y + tile_size + padding)
            x0 = max(0, x - padding)
            x1 = min(width, x + tile_size + padding)

            if before_tile is not None:
                before_tile()
            enhanced = forward(tensor[:, :, y0:y1, x0:x1])

            top = (y - y0) * scale
            left = (x - x0) * scale
            region_height = min(tile_size, height - y) * scale
            region_width = min(tile_size, width - x) * scale
            output[
                :, :, y * scale : y * scale + region_height, x * scale : x * scale + region_width
            ] = enhanced[:, :, top : top + region_height, left : left + region_width]
    return output
