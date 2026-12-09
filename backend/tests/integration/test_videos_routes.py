"""Video routes: multipart upload, dedup, magic bytes, size/duration limits, list, delete."""

from __future__ import annotations

from uuid import uuid4

import pytest
from httpx import AsyncClient, Response

from backend.application.ports import VideoMetadata
from backend.core.config import Settings
from backend.tests.fakes import FakeProbe

PASSWORD = "Sup3r-Secret-Pass!"
MP4_BYTES = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
MP4_BYTES_ALT = b"\x00\x00\x00\x18ftypisom" + b"\x01" * 64
MKV_BYTES = b"\x1aE\xdf\xa3" + b"\x00" * 64


async def _auth_headers(client: AsyncClient, email: str = "video@example.com") -> dict[str, str]:
    await client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD})
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    token: str = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def _upload(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    filename: str = "clip.mp4",
    content: bytes = MP4_BYTES,
    content_type: str = "video/mp4",
) -> Response:
    return await client.post(
        "/api/v1/videos/upload",
        headers=headers,
        files={"file": (filename, content, content_type)},
    )


async def test_upload_requires_auth(async_client: AsyncClient) -> None:
    response = await _upload(async_client, headers={})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


async def test_upload_creates_video(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    response = await _upload(async_client, headers)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "uploaded"
    assert body["filename"] == "clip.mp4"
    assert len(body["sha256"]) == 64
    assert body["size_bytes"] == len(MP4_BYTES)
    assert "storage_path" not in body


async def test_upload_accepts_mkv_magic_bytes(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    response = await _upload(
        async_client,
        headers,
        filename="clip.mkv",
        content=MKV_BYTES,
        content_type="video/x-matroska",
    )
    assert response.status_code == 201, response.text
    assert response.json()["ext"] == "mkv"


async def test_upload_duplicate_returns_409_with_existing_id(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    first = await _upload(async_client, headers)
    assert first.status_code == 201

    second = await _upload(async_client, headers)
    assert second.status_code == 409
    error = second.json()["error"]
    assert error["code"] == "duplicate_resource"
    assert first.json()["id"] in error["message"]


async def test_upload_rejects_non_video_magic_bytes(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    response = await _upload(async_client, headers, content=b"this is not a video")

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_media_type"


async def test_upload_rejects_unsupported_extension(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    response = await _upload(async_client, headers, filename="clip.avi")
    assert response.status_code == 415


async def test_upload_rejects_oversize(
    async_client: AsyncClient,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = await _auth_headers(async_client)
    monkeypatch.setattr(test_settings, "video_max_size_mb", 0)
    response = await _upload(async_client, headers)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


async def test_probe_persists_metadata(async_client: AsyncClient, probe: FakeProbe) -> None:
    headers = await _auth_headers(async_client)
    uploaded = await _upload(async_client, headers)
    video_id = uploaded.json()["id"]

    response = await async_client.post(f"/api/v1/videos/{video_id}/probe", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "probed"
    assert body["width"] == 640
    assert body["height"] == 360
    assert body["fps"] == 30.0
    assert body["duration_seconds"] == 10.0
    assert body["codec"] == "h264"
    assert len(probe.calls) == 1


async def test_probe_rejects_duration_above_limit(
    async_client: AsyncClient, probe: FakeProbe
) -> None:
    headers = await _auth_headers(async_client)
    uploaded = await _upload(async_client, headers)
    video_id = uploaded.json()["id"]
    probe.metadata = VideoMetadata(
        width=640, height=360, duration_seconds=120.0, fps=30.0, codec="h264"
    )

    response = await async_client.post(f"/api/v1/videos/{video_id}/probe", headers=headers)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert "exceeds" in response.json()["error"]["message"]


async def test_probe_unknown_video_returns_404(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    response = await async_client.post(f"/api/v1/videos/{uuid4()}/probe", headers=headers)
    assert response.status_code == 404


async def test_list_videos_paginates_and_filters(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    first = await _upload(async_client, headers)
    await _upload(async_client, headers, content=MP4_BYTES_ALT)

    all_videos = await async_client.get("/api/v1/videos", headers=headers)
    assert all_videos.status_code == 200
    assert all_videos.json()["total"] == 2
    assert len(all_videos.json()["items"]) == 2

    paged = await async_client.get("/api/v1/videos?limit=1&offset=1", headers=headers)
    assert paged.json()["total"] == 2
    assert len(paged.json()["items"]) == 1

    uploaded_filter = await async_client.get("/api/v1/videos?status=uploaded", headers=headers)
    assert uploaded_filter.json()["total"] == 2

    probed_filter = await async_client.get("/api/v1/videos?status=probed", headers=headers)
    assert probed_filter.json()["total"] == 0

    await async_client.post(f"/api/v1/videos/{first.json()['id']}/probe", headers=headers)
    probed_after = await async_client.get("/api/v1/videos?status=probed", headers=headers)
    assert probed_after.json()["total"] == 1


async def test_get_video_by_id_and_404(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    uploaded = await _upload(async_client, headers)
    video_id = uploaded.json()["id"]

    found = await async_client.get(f"/api/v1/videos/{video_id}", headers=headers)
    assert found.status_code == 200
    assert found.json()["id"] == video_id

    missing = await async_client.get(f"/api/v1/videos/{uuid4()}", headers=headers)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


async def test_content_endpoint_streams_the_stored_file(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    uploaded = await _upload(async_client, headers)
    video_id = uploaded.json()["id"]

    content = await async_client.get(f"/api/v1/videos/{video_id}/content")
    assert content.status_code == 200
    assert content.headers["content-type"].startswith("video/mp4")
    assert len(content.content) == len(MP4_BYTES)

    missing = await async_client.get(f"/api/v1/videos/{uuid4()}/content")
    assert missing.status_code == 404


async def test_soft_delete_video(async_client: AsyncClient) -> None:
    headers = await _auth_headers(async_client)
    uploaded = await _upload(async_client, headers)
    video_id = uploaded.json()["id"]

    deleted = await async_client.delete(f"/api/v1/videos/{video_id}", headers=headers)
    assert deleted.status_code == 204

    after = await async_client.get(f"/api/v1/videos/{video_id}", headers=headers)
    assert after.status_code == 200
    assert after.json()["status"] == "deleted"

    again = await async_client.delete(f"/api/v1/videos/{video_id}", headers=headers)
    assert again.status_code == 204

    probed = await async_client.post(f"/api/v1/videos/{video_id}/probe", headers=headers)
    assert probed.status_code == 404
