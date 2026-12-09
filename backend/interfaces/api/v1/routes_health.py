"""Health / readiness routes. Mounted at the app root (no /api/v1 prefix)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from backend.application.ports import ComponentHealth, HealthPort
from backend.interfaces.deps import get_health
from backend.interfaces.schemas.health import ComponentStatus, HealthStatus, ReadinessStatus

router = APIRouter(tags=["health"])

HealthDep = Annotated[HealthPort, Depends(get_health)]


def _to_status(response: Response, health: ComponentHealth) -> ComponentStatus:
    if not health.ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ComponentStatus(name=health.name, ok=health.ok, detail=health.detail)


@router.get("/healthz", response_model=HealthStatus, summary="Liveness probe")
async def healthz() -> HealthStatus:
    """Process is alive. Never touches dependencies."""
    return HealthStatus(status="ok")


@router.get("/readyz", response_model=ReadinessStatus, summary="Readiness probe")
async def readyz(response: Response, health: HealthDep) -> ReadinessStatus:
    """All serving dependencies must be reachable (DB, Redis, LLM, FFmpeg)."""
    components = [
        await health.check_db(),
        await health.check_redis(),
        await health.check_llm(),
        await health.check_ffmpeg(),
    ]
    ready = all(component.ok for component in components)
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessStatus(
        status="ready" if ready else "not_ready",
        components=[ComponentStatus(name=c.name, ok=c.ok, detail=c.detail) for c in components],
    )


@router.get("/health/db", response_model=ComponentStatus, summary="Database health")
async def health_db(response: Response, health: HealthDep) -> ComponentStatus:
    return _to_status(response, await health.check_db())


@router.get("/health/redis", response_model=ComponentStatus, summary="Redis health")
async def health_redis(response: Response, health: HealthDep) -> ComponentStatus:
    return _to_status(response, await health.check_redis())


@router.get("/health/llm", response_model=ComponentStatus, summary="LLM advisory endpoint health")
async def health_llm(response: Response, health: HealthDep) -> ComponentStatus:
    return _to_status(response, await health.check_llm())


@router.get("/health/gpu", response_model=ComponentStatus, summary="GPU / VRAM health")
async def health_gpu(response: Response, health: HealthDep) -> ComponentStatus:
    return _to_status(response, await health.check_gpu())
