"""Assistant routes: LLM-advisory model selection."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from backend.application.ports import LlmPort, VideoRepositoryPort
from backend.application.use_cases.suggest_model import SuggestModel
from backend.domain.entities import User
from backend.domain.value_objects import VideoId
from backend.interfaces.deps import get_current_user, get_llm, get_video_repo
from backend.interfaces.schemas.assistant import ModelSuggestionResponse, SuggestModelRequest

router = APIRouter(prefix="/assistant", tags=["assistant"])

CurrentUser = Annotated[User, Depends(get_current_user)]
VideoRepo = Annotated[VideoRepositoryPort, Depends(get_video_repo)]
LlmDep = Annotated[LlmPort, Depends(get_llm)]


def get_suggest_model(video_repo: VideoRepo, llm: LlmDep) -> SuggestModel:
    return SuggestModel(video_repo=video_repo, llm=llm)


SuggestModelDep = Annotated[SuggestModel, Depends(get_suggest_model)]


@router.post(
    "/suggest-model",
    response_model=ModelSuggestionResponse,
    summary="Advisory model suggestion (validated, never dispatched directly)",
)
async def suggest_model(
    payload: SuggestModelRequest, current_user: CurrentUser, use_case: SuggestModelDep
) -> ModelSuggestionResponse:
    suggestion = await use_case.execute(VideoId(payload.video_id))
    return ModelSuggestionResponse.model_validate(suggestion.model_dump())
