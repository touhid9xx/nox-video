"""Use case: ask the LLM for a model suggestion, falling back to a safe default."""

from __future__ import annotations

from dataclasses import dataclass

from backend.application.ports import (
    LlmPort,
    ModelSuggestion,
    VideoCharacteristics,
    VideoRepositoryPort,
)
from backend.core.logging import get_logger
from backend.domain.exceptions import LLMAdvisoryError, ResourceNotFoundError, ValidationError
from backend.domain.value_objects import VideoId, VideoStatus

log = get_logger("vsr.suggest_model")

SAFE_DEFAULT = ModelSuggestion(
    model="real_esrgan", tile=256, fp16=True, reason="LLM unavailable, safe default"
)


@dataclass
class SuggestModel:
    video_repo: VideoRepositoryPort
    llm: LlmPort

    async def execute(self, video_id: VideoId) -> ModelSuggestion:
        video = await self.video_repo.get_by_id(video_id)
        if video is None or video.status is VideoStatus.DELETED:
            raise ResourceNotFoundError(f"Video {video_id} not found")
        if video.width <= 0 or video.height <= 0:
            raise ValidationError("Video must be probed before requesting a suggestion")

        characteristics = VideoCharacteristics(
            width=video.width,
            height=video.height,
            duration_seconds=video.duration_seconds,
            fps=video.fps,
            codec=video.codec,
        )
        try:
            return await self.llm.suggest_model(characteristics)
        except LLMAdvisoryError as exc:
            log.warning("llm_suggestion_fallback", error=str(exc), safe_default=SAFE_DEFAULT.model)
            return SAFE_DEFAULT
