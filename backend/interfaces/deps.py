"""FastAPI DI providers. They READ from app.state.container and never construct adapters."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Request

from backend.application.ports import HealthPort
from backend.core.config import Settings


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
