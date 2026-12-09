"""Assistant API schemas (LLM advisory only)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class SuggestModelRequest(BaseModel):
    video_id: UUID


class ModelSuggestionResponse(BaseModel):
    model: Literal["real_esrgan", "edvr", "swinir"]
    tile: int
    fp16: bool
    reason: str
