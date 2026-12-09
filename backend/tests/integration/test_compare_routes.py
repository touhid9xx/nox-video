"""Compare + reports routes (mock model mode)."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from backend.composition.container import Container
from backend.domain.value_objects import JobId
from backend.tests.factories import make_enhancement_run, make_video

PASSWORD = "Sup3r-Secret-Pass!"


async def _auth_headers(client: AsyncClient, email: str = "compare@example.com") -> dict[str, str]:
    await client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD})
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    token: str = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_compare_creates_report_and_jobs(
    async_client: AsyncClient, container: Container
) -> None:
    headers = await _auth_headers(async_client)
    video = await container.video_repo.add(make_video())

    response = await async_client.post(
        "/api/v1/compare",
        headers=headers,
        json={
            "video_id": str(video.id),
            "model_names": ["real_esrgan", "edvr"],
            "config": {"tile": 256},
        },
    )
    assert response.status_code == 202, response.text
    report = response.json()
    assert report["source_video_id"] == str(video.id)
    assert len(report["job_ids"]) == 2

    fetched = await async_client.get(f"/api/v1/compare/{report['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == report["id"]

    jobs = await async_client.get(f"/api/v1/jobs?video_id={video.id}", headers=headers)
    assert jobs.status_code == 200
    assert {job["id"] for job in jobs.json()} == set(report["job_ids"])

    reports = await async_client.get("/api/v1/reports", headers=headers)
    assert reports.status_code == 200
    assert [item["id"] for item in reports.json()] == [report["id"]]

    job_id = UUID(report["job_ids"][0])
    await container.run_repo.add(replace(make_enhancement_run(JobId(job_id)), psnr=27.5, ssim=0.88))
    metrics = await async_client.get(f"/api/v1/compare/{report['id']}/metrics", headers=headers)
    assert metrics.status_code == 200
    rows = metrics.json()
    assert len(rows) == 2
    first = next(row for row in rows if row["job_id"] == str(job_id))
    assert first["psnr"] == pytest.approx(27.5)
    assert first["ssim"] == pytest.approx(0.88)
    assert next(row for row in rows if row["job_id"] != str(job_id))["psnr"] is None


async def test_compare_rejects_empty_model_list(
    async_client: AsyncClient, container: Container
) -> None:
    headers = await _auth_headers(async_client)
    video = await container.video_repo.add(make_video())
    response = await async_client.post(
        "/api/v1/compare",
        headers=headers,
        json={"video_id": str(video.id), "model_names": []},
    )
    assert response.status_code == 422


async def test_compare_unknown_video_returns_404(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    response = await async_client.post(
        "/api/v1/compare",
        headers=headers,
        json={"video_id": str(uuid4()), "model_names": ["swinir"]},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
