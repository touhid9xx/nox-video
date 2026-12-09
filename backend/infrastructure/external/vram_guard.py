"""NVML-backed VRAM guard (hard 6 GB ceiling, abort at the configured limit)."""

from __future__ import annotations

import pynvml

from backend.domain.exceptions import VRAMLimitError

_MB = 1024 * 1024


class NvmlVramGuard:
    """Implements VramGuardPort. NVML failures degrade to 0 MB (no GPU / mock dev)."""

    def __init__(self, limit_mb: int, device_index: int = 0) -> None:
        self._limit_mb = limit_mb
        self._device_index = device_index
        self._peak_mb = 0

    def reset_peak(self) -> None:
        self._peak_mb = 0

    @property
    def peak_mb(self) -> int:
        return self._peak_mb

    def used_mb(self) -> int:
        try:
            pynvml.nvmlInit()
            try:
                handle = pynvml.nvmlDeviceGetHandleByIndex(self._device_index)
                memory = pynvml.nvmlDeviceGetMemoryInfo(handle)
                return int(memory.used // _MB)
            finally:
                pynvml.nvmlShutdown()
        except Exception:  # noqa: BLE001 - NVML is optional in mock/CPU environments
            return 0

    def check(self) -> int:
        used = self.used_mb()
        if used > self._peak_mb:
            self._peak_mb = used
        if self._limit_mb > 0 and used >= self._limit_mb:
            raise VRAMLimitError(f"VRAM usage {used} MB reached the {self._limit_mb} MB limit")
        return used
