"""Auth API integration tests: register, login, refresh rotation, logout, RBAC, rate limit."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, FastAPI
from httpx import AsyncClient

from backend.application.use_cases.register_user import RegisterUser
from backend.composition.container import Container
from backend.domain.entities import User
from backend.domain.value_objects import Role
from backend.interfaces.deps import require_admin
from backend.interfaces.rate_limit import limiter

PASSWORD = "Sup3r-Secret-Pass!"


async def _register(client: AsyncClient, email: str, password: str = PASSWORD) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/auth/register", json={"email": email, "password": password}
    )
    assert response.status_code == 201, response.text
    data: dict[str, Any] = response.json()
    return data


async def _login(client: AsyncClient, email: str, password: str = PASSWORD) -> dict[str, Any]:
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()
    return data


async def test_register_returns_201_without_password(async_client: AsyncClient) -> None:
    user = await _register(async_client, "alice@example.com")
    assert user["email"] == "alice@example.com"
    assert user["role"] == "viewer"
    assert "hashed_password" not in user
    assert "password" not in user


async def test_register_duplicate_email_returns_409(async_client: AsyncClient) -> None:
    await _register(async_client, "dup@example.com")
    response = await async_client.post(
        "/api/v1/auth/register", json={"email": "DUP@example.com", "password": PASSWORD}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "duplicate_resource"


async def test_register_weak_password_returns_422(async_client: AsyncClient) -> None:
    response = await async_client.post(
        "/api/v1/auth/register", json={"email": "weak@example.com", "password": "weak"}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "request_validation_error"


async def test_login_returns_token_pair(async_client: AsyncClient) -> None:
    await _register(async_client, "bob@example.com")
    tokens = await _login(async_client, "bob@example.com")
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["token_type"] == "bearer"


async def test_login_bad_password_returns_401(async_client: AsyncClient) -> None:
    await _register(async_client, "carol@example.com")
    response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "carol@example.com", "password": "Wrong-Pass-123!"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


async def test_refresh_rotation_invalidates_the_old_token(async_client: AsyncClient) -> None:
    await _register(async_client, "dave@example.com")
    tokens = await _login(async_client, "dave@example.com")

    first = await async_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert first.status_code == 200
    rotated: dict[str, Any] = first.json()
    assert rotated["refresh_token"] != tokens["refresh_token"]

    reuse = await async_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "unauthenticated"

    second = await async_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": rotated["refresh_token"]}
    )
    assert second.status_code == 200


async def test_logout_blacklists_the_refresh_token(async_client: AsyncClient) -> None:
    await _register(async_client, "erin@example.com")
    tokens = await _login(async_client, "erin@example.com")
    logout = await async_client.post(
        "/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}
    )
    assert logout.status_code == 204
    refresh = await async_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh.status_code == 401


async def test_me_requires_a_bearer_token(async_client: AsyncClient) -> None:
    missing = await async_client.get("/api/v1/auth/me")
    assert missing.status_code == 401

    await _register(async_client, "frank@example.com")
    tokens = await _login(async_client, "frank@example.com")
    me = await async_client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["email"] == "frank@example.com"


async def test_rbac_admin_only_route(
    app: FastAPI, async_client: AsyncClient, container: Container
) -> None:
    @app.get("/_test/admin-only")
    async def _admin_only(user: Annotated[User, Depends(require_admin)]) -> dict[str, str]:
        return {"role": user.role.value}

    admin = await RegisterUser(user_repo=container.user_repo).execute(
        "admin@example.com", PASSWORD, role=Role.ADMIN
    )
    await RegisterUser(user_repo=container.user_repo).execute("viewer@example.com", PASSWORD)
    assert admin.role is Role.ADMIN

    admin_tokens = await _login(async_client, "admin@example.com")
    viewer_tokens = await _login(async_client, "viewer@example.com")

    admin_response = await async_client.get(
        "/_test/admin-only", headers={"Authorization": f"Bearer {admin_tokens['access_token']}"}
    )
    assert admin_response.status_code == 200

    viewer_response = await async_client.get(
        "/_test/admin-only", headers={"Authorization": f"Bearer {viewer_tokens['access_token']}"}
    )
    assert viewer_response.status_code == 403

    anonymous = await async_client.get("/_test/admin-only")
    assert anonymous.status_code == 401


async def test_login_is_rate_limited(async_client: AsyncClient) -> None:
    limiter.reset()
    limiter.enabled = True

    await _register(async_client, "rate@example.com")
    responses = [
        await async_client.post(
            "/api/v1/auth/login",
            json={"email": "rate@example.com", "password": "Wrong-Pass-123!"},
        )
        for _ in range(6)
    ]
    statuses = [response.status_code for response in responses]
    assert statuses[:5] == [401] * 5
    assert statuses[5] == 429
    assert responses[5].json()["error"]["code"] == "rate_limited"
