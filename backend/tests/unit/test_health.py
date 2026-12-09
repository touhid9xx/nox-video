"""Health/readiness routes, request-id propagation and the uniform error envelope."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from backend.application.ports import ComponentHealth
from backend.composition.app_factory import create_app
from backend.domain.exceptions import ResourceNotFoundError
from backend.tests.fakes import FakeHealth, make_settings


async def test_healthz_returns_ok(async_client: AsyncClient) -> None:
    response = await async_client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_readyz_returns_component_flags(async_client: AsyncClient) -> None:
    response = await async_client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert {component["name"] for component in body["components"]} == {
        "db",
        "redis",
        "llm",
        "ffmpeg",
    }


async def test_readyz_returns_503_when_redis_down(
    async_client: AsyncClient, fake_health: FakeHealth
) -> None:
    fake_health.results["redis"] = ComponentHealth("redis", False, "connection refused")
    response = await async_client.get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    redis_component = next(c for c in body["components"] if c["name"] == "redis")
    assert redis_component == {"name": "redis", "ok": False, "detail": "connection refused"}


async def test_health_db_reports_ok(async_client: AsyncClient) -> None:
    response = await async_client.get("/health/db")
    assert response.status_code == 200
    assert response.json()["name"] == "db"
    assert response.json()["ok"] is True


async def test_health_gpu_reports_unavailable(
    async_client: AsyncClient, fake_health: FakeHealth
) -> None:
    fake_health.results["gpu"] = ComponentHealth("gpu", False, "no NVIDIA driver")
    response = await async_client.get("/health/gpu")
    assert response.status_code == 503
    assert response.json()["ok"] is False
    assert response.json()["detail"] == "no NVIDIA driver"


async def test_health_llm_reports_ok(async_client: AsyncClient) -> None:
    response = await async_client.get("/health/llm")
    assert response.status_code == 200
    assert response.json() == {"name": "llm", "ok": True, "detail": "fake"}


async def test_request_id_is_generated(async_client: AsyncClient) -> None:
    response = await async_client.get("/healthz")
    assert response.headers["X-Request-ID"]


async def test_request_id_is_propagated(async_client: AsyncClient) -> None:
    response = await async_client.get("/healthz", headers={"X-Request-ID": "req-123"})
    assert response.headers["X-Request-ID"] == "req-123"


async def test_error_envelope_for_unknown_route(async_client: AsyncClient) -> None:
    response = await async_client.get("/does-not-exist")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"]


async def test_error_envelope_for_domain_error(app: FastAPI, async_client: AsyncClient) -> None:
    @app.get("/_test/domain-error")
    async def _raise_domain_error() -> None:
        raise ResourceNotFoundError("video missing")

    response = await async_client.get("/_test/domain-error")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["message"] == "video missing"
    assert error["request_id"]


async def test_error_envelope_for_validation_error(app: FastAPI, async_client: AsyncClient) -> None:
    class Payload(BaseModel):
        count: int

    @app.post("/_test/validate")
    async def _validate(payload: Payload) -> dict[str, int]:
        return {"count": payload.count}

    response = await async_client.post("/_test/validate", json={"count": "nope"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "request_validation_error"


async def test_error_envelope_hides_unhandled_exception(app: FastAPI) -> None:
    @app.get("/_test/boom")
    async def _boom() -> None:
        raise RuntimeError("secret internal detail")

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/_test/boom")
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "internal_error"
    assert "secret internal detail" not in error["message"]


async def test_metrics_exposes_http_requests_total(async_client: AsyncClient) -> None:
    await async_client.get("/healthz")
    response = await async_client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text


def test_lifespan_builds_container_and_creates_directories(tmp_path: Path) -> None:
    settings = make_settings(
        video_storage_root=tmp_path / "videos",
        video_tmp_root=tmp_path / "tmp",
        video_artifacts_root=tmp_path / "artifacts",
        model_dir=tmp_path / "models",
    )
    application = create_app(settings)
    with TestClient(application) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        assert application.state.container is not None
    assert (tmp_path / "videos").is_dir()
    assert (tmp_path / "tmp").is_dir()
    assert (tmp_path / "artifacts").is_dir()
    assert (tmp_path / "models").is_dir()
