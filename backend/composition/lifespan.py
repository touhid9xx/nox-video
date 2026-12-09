"""Single lifespan: build the container on startup, dispose adapters on shutdown."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.composition.container import build_container
from backend.core.config import Settings
from backend.core.logging import get_logger
from backend.core.paths import build_paths, ensure_directories
from backend.infrastructure.external.prometheus_collectors import register_quality_collector


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    log = get_logger("vsr.lifespan")

    ensure_directories(build_paths(settings))
    container = build_container(settings)
    app.state.container = container
    # Quality gauges are produced by the worker process; the API exposes them from the DB.
    register_quality_collector(container.database.session_factory)

    if settings.model_mode == "mock":
        log.warning("model_mode_mock", detail="MODEL_MODE=mock: no GPU model is loaded")
    log.info(
        "app_startup",
        app_env=settings.app_env,
        llm_adapter=settings.llm_adapter,
        model_mode=settings.model_mode,
    )
    try:
        yield
    finally:
        await container.dispose()
        log.info("app_shutdown")
