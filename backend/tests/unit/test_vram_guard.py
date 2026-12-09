"""VRAM guard: peak tracking and hard-limit abort with mocked NVML."""

from __future__ import annotations

import pynvml
import pytest

from backend.domain.exceptions import VRAMLimitError
from backend.infrastructure.external.vram_guard import NvmlVramGuard

_MB = 1024 * 1024


class _Memory:
    def __init__(self, used_mb: int) -> None:
        self.used = used_mb * _MB
        self.total = 6144 * _MB
        self.free = (6144 - used_mb) * _MB


def _patch_nvml(monkeypatch: pytest.MonkeyPatch, used_mb: int) -> None:
    monkeypatch.setattr(pynvml, "nvmlInit", lambda: None)
    monkeypatch.setattr(pynvml, "nvmlShutdown", lambda: None)
    monkeypatch.setattr(pynvml, "nvmlDeviceGetHandleByIndex", lambda _index: object())
    monkeypatch.setattr(pynvml, "nvmlDeviceGetMemoryInfo", lambda _handle: _Memory(used_mb))


def test_check_below_limit_tracks_peak(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_nvml(monkeypatch, 1000)
    guard = NvmlVramGuard(limit_mb=5900)
    assert guard.check() == 1000
    assert guard.peak_mb == 1000

    guard.reset_peak()
    assert guard.peak_mb == 0


def test_check_aborts_at_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_nvml(monkeypatch, 6000)
    guard = NvmlVramGuard(limit_mb=5900)
    with pytest.raises(VRAMLimitError, match="5900"):
        guard.check()
    assert guard.peak_mb == 6000


def test_nvml_failure_degrades_to_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    def _raise() -> None:
        raise RuntimeError("no NVML")

    monkeypatch.setattr(pynvml, "nvmlInit", _raise)
    guard = NvmlVramGuard(limit_mb=5900)
    assert guard.check() == 0
    assert guard.peak_mb == 0
