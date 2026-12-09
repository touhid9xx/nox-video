"""RRDBNet: 4x forward shape and key-for-key compatibility with the official checkpoint."""

from __future__ import annotations

from pathlib import Path

import pytest
import torch

from backend.infrastructure.drivers.model_realesrgan.rrdbnet import RRDBNet

CHECKPOINT = Path(__file__).resolve().parents[3] / "models" / "RealESRGAN_x4plus.pth"


def test_rrdbnet_upscales_4x() -> None:
    model = RRDBNet(num_block=1).eval()
    with torch.no_grad():
        output = model(torch.rand(1, 3, 16, 16))
    assert output.shape == (1, 3, 64, 64)


@pytest.mark.skipif(not CHECKPOINT.exists(), reason="Real-ESRGAN checkpoint not downloaded")
def test_rrdbnet_matches_the_official_checkpoint() -> None:
    model = RRDBNet()
    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=True)
    model.load_state_dict(checkpoint["params_ema"], strict=True)
