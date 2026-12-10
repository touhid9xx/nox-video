"""PSNR/SSIM adapter (scikit-image) against a bicubic reference of the source frames."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image
from skimage.metrics import peak_signal_noise_ratio, structural_similarity

from backend.application.ports import QualityMetrics
from backend.domain.value_objects import ModelName

_MAX_PSNR = 100.0


def _evenly_spaced(items: list[Path], count: int) -> list[Path]:
    """Pick `count` items spread across the list (inclusive of both ends)."""
    if count <= 0:
        return []
    if len(items) <= count:
        return items
    if count == 1:
        return [items[0]]
    indexes = [round(index * (len(items) - 1) / (count - 1)) for index in range(count)]
    return [items[index] for index in indexes]


class SkimageQualityMetrics:
    """Implements QualityMetricsPort. Vendor arrays stay inside this adapter."""

    def compute(
        self,
        source_frames_dir: Path,
        enhanced_frames_dir: Path,
        *,
        scale: int,
        model_name: ModelName,
        sample_limit: int = 5,
    ) -> QualityMetrics:
        all_frames = sorted(source_frames_dir.glob("frame_*.png"))
        if not all_frames:
            return QualityMetrics(psnr=0.0, ssim=0.0)
        # Even sampling: the first N frames are often a static intro and would
        # misleadingly score ~perfect against a bicubic reference.
        source_frames = _evenly_spaced(all_frames, sample_limit)

        psnr_values: list[float] = []
        ssim_values: list[float] = []
        for frame_path in source_frames:
            enhanced_path = enhanced_frames_dir / frame_path.name
            if not enhanced_path.exists():
                continue
            with Image.open(frame_path) as image:
                reference = np.asarray(
                    image.convert("RGB").resize(
                        (image.width * scale, image.height * scale),
                        Image.Resampling.BICUBIC,
                    ),
                    dtype=np.float64,
                )
            with Image.open(enhanced_path) as image:
                enhanced = np.asarray(image.convert("RGB"), dtype=np.float64)
            if reference.shape != enhanced.shape:
                continue
            psnr_value = float(
                peak_signal_noise_ratio(  # type: ignore[no-untyped-call]
                    reference, enhanced, data_range=255.0
                )
            )
            # Identical frames give inf; clamp per frame so one perfect frame
            # cannot make the mean infinite.
            psnr_values.append(
                _MAX_PSNR if not math.isfinite(psnr_value) else min(psnr_value, _MAX_PSNR)
            )
            ssim_values.append(
                float(
                    structural_similarity(  # type: ignore[no-untyped-call]
                        reference, enhanced, data_range=255.0, channel_axis=2
                    )
                )
            )

        if not psnr_values:
            return QualityMetrics(psnr=0.0, ssim=0.0)

        psnr = float(np.mean(psnr_values))
        if not math.isfinite(psnr):
            psnr = _MAX_PSNR
        return QualityMetrics(psnr=min(psnr, _MAX_PSNR), ssim=float(np.mean(ssim_values)))
