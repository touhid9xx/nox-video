"""Composition root: the ONLY place adapters are instantiated."""

from __future__ import annotations

from dataclasses import dataclass

from backend.application.ports import HealthPort
from backend.core.config import Settings
from backend.infrastructure.external.system_health import SystemHealth


@dataclass
class Container:
    """Object graph handed to the interfaces layer via app.state.container."""

    settings: Settings
    health: HealthPort


def build_container(settings: Settings) -> Container:
    return Container(settings=settings, health=SystemHealth(settings))
