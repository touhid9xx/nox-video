"""Assistant route: advisory suggestion (fake LLM), auth and 404 handling."""

from __future__ import annotations

from uuid import uuid4

from httpx import AsyncClient

from backend.composition.container import Container
from backend.domain.value_objects import VideoStatus
from backend.tests.factories import make_video

PASSWORD = "Sup3r-Secret-Pass!"


async def _auth_headers(
    client: AsyncClient, email: str = "assistant@example.com"
) -> dict[str, str]:
    await client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD})
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    token: str = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_suggest_model_returns_validated_suggestion(
    async_client: AsyncClient, container: Container
) -> None:
    headers = await _auth_headers(async_client)
    video = await container.video_repo.add(make_video(status=VideoStatus.PROBED))

    response = await async_client.post(
        "/api/v1/assistant/suggest-model",
        headers=headers,
        json={"video_id": str(video.id)},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["model"] in {"real_esrgan", "edvr", "swinir"}
    assert 64 <= body["tile"] <= 512
    assert isinstance(body["fp16"], bool)
    assert body["reason"]


async def test_suggest_model_requires_auth(async_client: AsyncClient) -> None:
    response = await async_client.post(
        "/api/v1/assistant/suggest-model", json={"video_id": str(uuid4())}
    )
    assert response.status_code == 401


async def test_suggest_model_unknown_video_returns_404(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    response = await async_client.post(
        "/api/v1/assistant/suggest-model",
        headers=headers,
        json={"video_id": str(uuid4())},
    )
    assert response.status_code == 404
