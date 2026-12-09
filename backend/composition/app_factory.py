"""App factory: the single point of entry (SPE) for FastAPI construction."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from backend.composition.lifespan import lifespan
from backend.core.config import Settings
from backend.core.logging import configure_logging
from backend.interfaces.api.v1.routes_health import router as health_router
from backend.interfaces.errors import register_exception_handlers
from backend.interfaces.middleware.request_id import RequestIdMiddleware


def create_app(settings: Settings) -> FastAPI:
    """The only place in the codebase where FastAPI() is constructed."""
    configure_logging(settings.app_log_level)

    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Added last => outermost, so every response (including errors) carries X-Request-ID.
    app.add_middleware(RequestIdMiddleware)

    register_exception_handlers(app)
    app.include_router(health_router)

    Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
    return app
