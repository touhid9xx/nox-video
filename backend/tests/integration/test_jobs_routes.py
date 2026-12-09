"""Job routes: 202 enqueue + idempotency, job read, and SSE status/done events."""

from __future__ import annotations

from uuid import UUID, uuid4

from httpx import AsyncClient

from backend.application.ports import ProgressEvent
from backend.composition.container import Container
from backend.domain.value_objects import JobId, JobStatus
from backend.tests.factories import make_video
from backend.tests.fakes import FakeJobQueue, FakeProgressBus

PASSWORD = "Sup3r-Secret-Pass!"


async def _auth_headers(client: AsyncClient, email: str = "jobs@example.com") -> dict[str, str]:
    await client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD})
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    token: str = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def _enqueue(async_client: AsyncClient, headers: dict[str, str], container: Container) -> str:
    video = await container.video_repo.add(make_video())
    response = await async_client.post(
        "/api/v1/jobs",
        headers=headers,
        json={
            "video_id": str(video.id),
            "model_name": "real_esrgan",
            "config": {"tile": 256, "fp16": True},
        },
    )
    assert response.status_code == 202, response.text
    job_id: str = response.json()["id"]
    return job_id


async def test_enqueue_returns_202_and_is_idempotent(
    async_client: AsyncClient, container: Container, job_queue: FakeJobQueue
) -> None:
    headers = await _auth_headers(async_client)
    video = await container.video_repo.add(make_video())
    payload = {
        "video_id": str(video.id),
        "model_name": "real_esrgan",
        "config": {"tile": 256, "fp16": True},
    }

    first = await async_client.post("/api/v1/jobs", json=payload, headers=headers)
    assert first.status_code == 202
    second = await async_client.post(
        "/api/v1/jobs",
        json={**payload, "config": {"fp16": True, "tile": 256}},
        headers=headers,
    )
    assert second.status_code == 202
    assert first.json()["id"] == second.json()["id"]
    assert len(job_queue.enqueued) == 1
    assert str(job_queue.enqueued[0]) == first.json()["id"]


async def test_enqueue_unknown_video_returns_404(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    response = await async_client.post(
        "/api/v1/jobs",
        headers=headers,
        json={"video_id": str(uuid4()), "model_name": "edvr", "config": {}},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_get_job_returns_status(async_client: AsyncClient, container: Container) -> None:
    headers = await _auth_headers(async_client)
    job_id = await _enqueue(async_client, headers, container)

    response = await async_client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "queued"


async def test_list_jobs_for_a_video(async_client: AsyncClient, container: Container) -> None:
    headers = await _auth_headers(async_client)
    job_id = await _enqueue(async_client, headers, container)
    job = await container.job_repo.get_by_id(JobId(UUID(job_id)))
    assert job is not None

    response = await async_client.get(f"/api/v1/jobs?video_id={job.video_id}", headers=headers)
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [job_id]


async def test_stream_emits_status_and_done(
    async_client: AsyncClient, container: Container, progress_bus: FakeProgressBus
) -> None:
    headers = await _auth_headers(async_client)
    job_id = await _enqueue(async_client, headers, container)

    await progress_bus.publish(
        JobId(UUID(job_id)),
        ProgressEvent(event="progress", job_id=job_id, status="running", progress=0.5),
    )
    await progress_bus.publish(
        JobId(UUID(job_id)),
        ProgressEvent(
            event="done", job_id=job_id, status="completed", progress=1.0, vram_peak_mb=0
        ),
    )

    lines: list[str] = []
    async with async_client.stream("GET", f"/api/v1/stream/jobs/{job_id}") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        async for line in response.aiter_lines():
            lines.append(line)

    body = "\n".join(lines)
    assert "event: status" in body
    assert "event: progress" in body
    assert "event: done" in body


async def test_stream_for_completed_job_ends_with_done(
    async_client: AsyncClient, container: Container
) -> None:
    headers = await _auth_headers(async_client)
    job_id = await _enqueue(async_client, headers, container)

    job = await container.job_repo.get_by_id(JobId(UUID(job_id)))
    assert job is not None
    job.status = JobStatus.COMPLETED
    job.progress = 1.0
    job.vram_peak_mb = 0
    await container.job_repo.update(job)

    lines: list[str] = []
    async with async_client.stream("GET", f"/api/v1/stream/jobs/{job_id}") as response:
        async for line in response.aiter_lines():
            lines.append(line)

    body = "\n".join(lines)
    assert "event: status" in body
    assert "event: done" in body


async def test_stream_for_unknown_job_emits_error(async_client: AsyncClient) -> None:
    lines: list[str] = []
    async with async_client.stream("GET", f"/api/v1/stream/jobs/{uuid4()}") as response:
        async for line in response.aiter_lines():
            lines.append(line)
    assert "event: error" in "\n".join(lines)
