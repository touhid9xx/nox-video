"""Dashboard KPIs aggregated from videos/jobs/enhancement_runs."""

from __future__ import annotations

from dataclasses import replace

import pytest
from httpx import AsyncClient

from backend.composition.container import Container
from backend.domain.value_objects import JobStatus, VideoStatus
from backend.tests.factories import make_enhancement_run, make_job, make_video

PASSWORD = "Sup3r-Secret-Pass!"


async def _auth_headers(client: AsyncClient, email: str = "kpi@example.com") -> dict[str, str]:
    await client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD})
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    token: str = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_dashboard_kpis_return_aggregates(
    async_client: AsyncClient, container: Container
) -> None:
    headers = await _auth_headers(async_client)

    await container.video_repo.add(make_video(status=VideoStatus.PROBED))
    deleted = await container.video_repo.add(make_video())
    deleted.status = VideoStatus.DELETED
    await container.video_repo.update(deleted)

    first = await container.job_repo.add(make_job(status=JobStatus.COMPLETED))
    first.latency_seconds = 4.0
    first = await container.job_repo.update(first)
    second = await container.job_repo.add(make_job(config_hash="other", status=JobStatus.COMPLETED))
    second.latency_seconds = 6.0
    second = await container.job_repo.update(second)
    await container.job_repo.add(make_job(config_hash="queued", status=JobStatus.QUEUED))

    await container.run_repo.add(replace(make_enhancement_run(first.id), psnr=30.0, ssim=0.9))
    await container.run_repo.add(replace(make_enhancement_run(second.id), psnr=20.0, ssim=0.8))

    response = await async_client.get("/api/v1/dashboard/kpis", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["videos_total"] == 1  # soft-deleted videos are excluded
    assert body["jobs_completed"] == 2
    assert body["avg_latency_seconds"] == pytest.approx(5.0)
    assert body["avg_psnr"] == pytest.approx(25.0)
    assert body["top_model_by_psnr"] == "real_esrgan"


async def test_dashboard_kpis_require_auth(async_client: AsyncClient) -> None:
    response = await async_client.get("/api/v1/dashboard/kpis")
    assert response.status_code == 401
