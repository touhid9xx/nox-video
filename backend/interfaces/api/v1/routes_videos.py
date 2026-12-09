"""Video routes: upload (multipart), probe, list, detail, soft delete."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse

from backend.application.ports import (
    IncomingVideo,
    ProbePort,
    StoragePort,
    VideoRepositoryPort,
)
from backend.application.use_cases.delete_video import DeleteVideo
from backend.application.use_cases.probe_video import ProbeVideo
from backend.application.use_cases.upload_video import UploadVideo
from backend.core.config import Settings
from backend.domain.entities import User
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import UserId, VideoId, VideoStatus
from backend.interfaces.deps import (
    get_current_user,
    get_probe,
    get_settings,
    get_storage,
    get_video_repo,
)
from backend.interfaces.rate_limit import limiter, upload_rate_limit, user_or_ip_key
from backend.interfaces.schemas.videos import VideoListResponse, VideoResponse

router = APIRouter(prefix="/videos", tags=["videos"])

CurrentUser = Annotated[User, Depends(get_current_user)]
VideoRepo = Annotated[VideoRepositoryPort, Depends(get_video_repo)]
StorageDep = Annotated[StoragePort, Depends(get_storage)]
ProbeDep = Annotated[ProbePort, Depends(get_probe)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_upload_video(video_repo: VideoRepo, storage: StorageDep) -> UploadVideo:
    return UploadVideo(video_repo=video_repo, storage=storage)


def get_probe_video(video_repo: VideoRepo, probe: ProbeDep, settings: SettingsDep) -> ProbeVideo:
    return ProbeVideo(
        video_repo=video_repo,
        probe=probe,
        max_duration_seconds=settings.video_max_duration_seconds,
    )


def get_delete_video(video_repo: VideoRepo) -> DeleteVideo:
    return DeleteVideo(video_repo=video_repo)


UploadVideoDep = Annotated[UploadVideo, Depends(get_upload_video)]
ProbeVideoDep = Annotated[ProbeVideo, Depends(get_probe_video)]
DeleteVideoDep = Annotated[DeleteVideo, Depends(get_delete_video)]


@router.post(
    "/upload",
    response_model=VideoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a video (multipart)",
)
@limiter.limit(upload_rate_limit, key_func=user_or_ip_key)
async def upload_video(
    request: Request,
    current_user: CurrentUser,
    use_case: UploadVideoDep,
    file: Annotated[UploadFile, File(description="Video file (mp4 / mkv / mov)")],
) -> VideoResponse:
    video = await use_case.execute(
        owner_id=current_user.id,
        incoming=IncomingVideo(
            filename=file.filename or "upload",
            content_type=file.content_type or "application/octet-stream",
            stream=file.file,
        ),
    )
    return VideoResponse.model_validate(video)


@router.post(
    "/{video_id}/probe",
    response_model=VideoResponse,
    summary="Probe a video with ffprobe and persist resolution/fps/duration",
)
async def probe_video(
    video_id: UUID, current_user: CurrentUser, use_case: ProbeVideoDep
) -> VideoResponse:
    video = await use_case.execute(VideoId(video_id))
    return VideoResponse.model_validate(video)


@router.get("", response_model=VideoListResponse, summary="List videos (paginated + filters)")
async def list_videos(
    video_repo: VideoRepo,
    current_user: CurrentUser,
    status_filter: Annotated[VideoStatus | None, Query(alias="status")] = None,
    owner_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> VideoListResponse:
    owner = UserId(owner_id) if owner_id is not None else None
    items = await video_repo.list(owner_id=owner, status=status_filter, limit=limit, offset=offset)
    total = await video_repo.count(owner_id=owner, status=status_filter)
    return VideoListResponse(
        items=[VideoResponse.model_validate(video) for video in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{video_id}/content",
    summary="Stream the stored video file (UUID acts as the capability)",
    response_class=FileResponse,
)
async def get_video_content(video_id: UUID, video_repo: VideoRepo) -> FileResponse:
    # Public on purpose: <video src> cannot send an Authorization header.
    video = await video_repo.get_by_id(VideoId(video_id))
    if video is None or video.status is VideoStatus.DELETED:
        raise ResourceNotFoundError(f"Video {video_id} not found")
    path = Path(video.storage_path)
    if not path.exists():
        raise ResourceNotFoundError(f"Stored file for video {video_id} is missing")
    return FileResponse(path, media_type="video/mp4", filename=video.filename)


@router.get("/{video_id}", response_model=VideoResponse, summary="Get a video")
async def get_video(
    video_id: UUID, current_user: CurrentUser, video_repo: VideoRepo
) -> VideoResponse:
    video = await video_repo.get_by_id(VideoId(video_id))
    if video is None:
        raise ResourceNotFoundError(f"Video {video_id} not found")
    return VideoResponse.model_validate(video)


@router.delete(
    "/{video_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-delete a video",
)
async def delete_video(
    video_id: UUID, current_user: CurrentUser, use_case: DeleteVideoDep
) -> Response:
    await use_case.execute(VideoId(video_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
