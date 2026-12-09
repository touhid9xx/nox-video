"""Official checkpoints load key-for-key into the in-repo architectures.

Skipped in CI (checkpoints are gitignored); run locally after downloading models.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import torch

from backend.infrastructure.drivers.model_edvr.edvr_arch import EDVR
from backend.infrastructure.drivers.model_swinir import build_swinir_large

MODELS_DIR = Path(__file__).resolve().parents[3] / "models"

EDVR_CHECKPOINT = MODELS_DIR / "EDVR_M_woTSA_x4_SR_REDS_official-1edf645c.pth"
SWINIR_CHECKPOINT = MODELS_DIR / "003_realSR_BSRGAN_DFOWMFC_s64w8_SwinIR-L_x4_GAN.pth"


@pytest.mark.skipif(not EDVR_CHECKPOINT.exists(), reason="EDVR checkpoint not downloaded")
def test_edvr_checkpoint_matches_architecture() -> None:
    model = EDVR(num_frame=5, with_tsa=False)
    checkpoint = torch.load(EDVR_CHECKPOINT, map_location="cpu", weights_only=True)
    state = checkpoint.get("params_ema") or checkpoint.get("params") or checkpoint
    model.load_state_dict(state, strict=True)


@pytest.mark.skipif(not SWINIR_CHECKPOINT.exists(), reason="SwinIR checkpoint not downloaded")
def test_swinir_checkpoint_matches_architecture() -> None:
    model = build_swinir_large()
    checkpoint = torch.load(SWINIR_CHECKPOINT, map_location="cpu", weights_only=True)
    model.load_state_dict(checkpoint["params_ema"], strict=True)
