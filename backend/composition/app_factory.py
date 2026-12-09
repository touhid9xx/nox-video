"""App factory: the single point of entry (SPE) for FastAPI construction."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from backend.composition.lifespan import lifespan
from backend.core.config import Settings
from backend.core.logging import configure_logging
from backend.interfaces.api.v1.routes_assistant import router as assistant_router
from backend.interfaces.api.v1.routes_auth import router as auth_router
from backend.interfaces.api.v1.routes_compare import router as compare_router
from backend.interfaces.api.v1.routes_dashboard import router as dashboard_router
from backend.interfaces.api.v1.routes_health import router as health_router
from backend.interfaces.api.v1.routes_jobs import router as jobs_router
from backend.interfaces.api.v1.routes_reports import router as reports_router
from backend.interfaces.api.v1.routes_videos import router as videos_router
from backend.interfaces.errors import register_exception_handlers
from backend.interfaces.middleware.request_id import RequestIdMiddleware
from backend.interfaces.rate_limit import configure_rate_limits, limiter


def create_app(settings: Settings) -> FastAPI:
    """The only place in the codebase where FastAPI() is constructed."""
    configure_logging(settings.app_log_level)
    configure_rate_limits(
        login=settings.rate_limit_login,
        upload=settings.rate_limit_upload,
        run_job=settings.rate_limit_run_job,
    )

    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    app.state.settings = settings
    app.state.limiter = limiter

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
    app.include_router(auth_router, prefix=settings.api_v1_prefix)
    app.include_router(videos_router, prefix=settings.api_v1_prefix)
    app.include_router(jobs_router, prefix=settings.api_v1_prefix)
    app.include_router(compare_router, prefix=settings.api_v1_prefix)
    app.include_router(reports_router, prefix=settings.api_v1_prefix)
    app.include_router(assistant_router, prefix=settings.api_v1_prefix)
    app.include_router(dashboard_router, prefix=settings.api_v1_prefix)

    Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
    return app
