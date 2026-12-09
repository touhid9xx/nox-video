"""Pure value objects shared by the domain and the layers above it."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, StrEnum
from typing import NewType
from uuid import UUID

UserId = NewType("UserId", UUID)
VideoId = NewType("VideoId", UUID)
JobId = NewType("JobId", UUID)
ModelName = NewType("ModelName", str)


class Role(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    VRAM_LIMIT = "vram_limit"


class VideoStatus(StrEnum):
    UPLOADED = "uploaded"
    PROBED = "probed"
    DELETED = "deleted"


TERMINAL_JOB_STATUSES = frozenset({JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.VRAM_LIMIT})


class ScaleFactor(IntEnum):
    X2 = 2
    X4 = 4


@dataclass(frozen=True, slots=True)
class Resolution:
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("Resolution width and height must be positive")

    @property
    def pixels(self) -> int:
        return self.width * self.height
