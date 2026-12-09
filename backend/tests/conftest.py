"""Shared fixtures: fake ports + an app wired with a test container (no Redis/Celery/torch/LLM)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.composition.app_factory import create_app
from backend.composition.container import Container
from backend.core.config import Settings
from backend.tests.fakes import FakeHealth, make_settings


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return make_settings(
        video_storage_root=tmp_path / "videos",
        video_tmp_root=tmp_path / "tmp",
        video_artifacts_root=tmp_path / "artifacts",
        model_dir=tmp_path / "models",
    )


@pytest.fixture
def fake_health() -> FakeHealth:
    return FakeHealth()


@pytest.fixture
def container(test_settings: Settings, fake_health: FakeHealth) -> Container:
    return Container(settings=test_settings, health=fake_health)


@pytest.fixture
def app(test_settings: Settings, container: Container) -> FastAPI:
    application = create_app(test_settings)
    # Bypass the lifespan: unit tests never touch real DB/Redis/GPU clients.
    application.state.container = container
    return application


@pytest_asyncio.fixture
async def async_client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
