"""FastAPI DI providers. They READ from app.state.container and never construct adapters."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.application.ports import (
    ComparisonReportRepositoryPort,
    EnhancementRunRepositoryPort,
    HealthPort,
    JobQueuePort,
    JobRepositoryPort,
    KpiRepositoryPort,
    LlmPort,
    ProbePort,
    ProgressBusPort,
    RefreshTokenBlacklistPort,
    StoragePort,
    UserRepositoryPort,
    VideoRepositoryPort,
)
from backend.core.config import Settings
from backend.core.security import TokenService
from backend.domain.entities import User
from backend.domain.exceptions import AuthenticationError, AuthorizationError
from backend.domain.value_objects import Role, UserId


def get_container(request: Request) -> Any:
    """Return the composition-root container attached by the lifespan.

    Typed as Any on purpose: interfaces must not import composition (outermost layer).
    """
    container = getattr(request.app.state, "container", None)
    if container is None:
        raise RuntimeError("Application container is not initialized")
    return container


def get_settings(container: Annotated[Any, Depends(get_container)]) -> Settings:
    settings: Settings = container.settings
    return settings


def get_health(container: Annotated[Any, Depends(get_container)]) -> HealthPort:
    health: HealthPort = container.health
    return health


def get_user_repo(container: Annotated[Any, Depends(get_container)]) -> UserRepositoryPort:
    user_repo: UserRepositoryPort = container.user_repo
    return user_repo


def get_refresh_blacklist(
    container: Annotated[Any, Depends(get_container)],
) -> RefreshTokenBlacklistPort:
    blacklist: RefreshTokenBlacklistPort = container.refresh_blacklist
    return blacklist


def get_token_service(container: Annotated[Any, Depends(get_container)]) -> TokenService:
    token_service: TokenService = container.token_service
    return token_service


def get_llm(container: Annotated[Any, Depends(get_container)]) -> LlmPort:
    llm: LlmPort = container.llm
    return llm


def get_kpi_repo(container: Annotated[Any, Depends(get_container)]) -> KpiRepositoryPort:
    kpi_repo: KpiRepositoryPort = container.kpi_repo
    return kpi_repo


def get_video_repo(container: Annotated[Any, Depends(get_container)]) -> VideoRepositoryPort:
    video_repo: VideoRepositoryPort = container.video_repo
    return video_repo


def get_storage(container: Annotated[Any, Depends(get_container)]) -> StoragePort:
    storage: StoragePort = container.storage
    return storage


def get_probe(container: Annotated[Any, Depends(get_container)]) -> ProbePort:
    probe: ProbePort = container.probe
    return probe


def get_job_repo(container: Annotated[Any, Depends(get_container)]) -> JobRepositoryPort:
    job_repo: JobRepositoryPort = container.job_repo
    return job_repo


def get_job_queue(container: Annotated[Any, Depends(get_container)]) -> JobQueuePort:
    job_queue: JobQueuePort = container.job_queue
    return job_queue


def get_progress_bus(container: Annotated[Any, Depends(get_container)]) -> ProgressBusPort:
    progress_bus: ProgressBusPort = container.progress_bus
    return progress_bus


def get_comparison_report_repo(
    container: Annotated[Any, Depends(get_container)],
) -> ComparisonReportRepositoryPort:
    report_repo: ComparisonReportRepositoryPort = container.report_repo
    return report_repo


def get_enhancement_run_repo(
    container: Annotated[Any, Depends(get_container)],
) -> EnhancementRunRepositoryPort:
    run_repo: EnhancementRunRepositoryPort = container.run_repo
    return run_repo


_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    user_repo: Annotated[UserRepositoryPort, Depends(get_user_repo)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> User:
    if credentials is None:
        raise AuthenticationError("Missing bearer token")
    claims = token_service.try_decode_access(credentials.credentials)
    if claims is None:
        raise AuthenticationError("Invalid or expired access token")
    try:
        user_id = UserId(UUID(str(claims.get("sub", ""))))
    except ValueError as exc:
        raise AuthenticationError("Invalid access token subject") from exc
    user = await user_repo.get_by_id(user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User is not active")
    # Exposed for per-user rate-limit keys (slowapi key_func).
    request.state.user = user
    return user


async def require_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role is not Role.ADMIN:
        raise AuthorizationError("Admin role required")
    return user


async def require_operator(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role not in (Role.ADMIN, Role.OPERATOR):
        raise AuthorizationError("Operator role required")
    return user
