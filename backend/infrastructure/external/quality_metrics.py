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
        source_frames = sorted(source_frames_dir.glob("frame_*.png"))[:sample_limit]
        if not source_frames:
            return QualityMetrics(psnr=0.0, ssim=0.0)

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
            psnr_values.append(
                float(
                    peak_signal_noise_ratio(  # type: ignore[no-untyped-call]
                        reference, enhanced, data_range=255.0
                    )
                )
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
