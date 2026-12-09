"""Core helpers: settings validation, security, logging redaction, paths, health adapter."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import jwt
import pynvml
import pytest
from pydantic import ValidationError as PydanticValidationError

from backend.core.config import Settings
from backend.core.logging import REDACTED, redact_processor
from backend.core.paths import build_paths, ensure_directories
from backend.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from backend.infrastructure.external.system_health import SystemHealth
from backend.tests.fakes import make_settings


def _settings(**overrides: Any) -> Settings:
    return make_settings(**overrides)


# --- Settings -----------------------------------------------------------------


def test_settings_require_token_for_opencode_adapter() -> None:
    with pytest.raises(PydanticValidationError):
        _settings(llm_adapter="opencode", opencode_api_token="")


def test_settings_allow_fake_adapter_without_token() -> None:
    assert _settings().llm_adapter == "fake"


def test_settings_default_model_mode_is_mock() -> None:
    # Direct call (not the helper) so we assert the real field default.
    settings = Settings(_env_file=None, llm_adapter="fake")  # type: ignore[call-arg]
    assert settings.model_mode == "mock"


def test_settings_compose_chat_completions_url() -> None:
    settings = _settings(llm_base_url="https://example.test/v1/")
    assert settings.llm_chat_completions_url == "https://example.test/v1/chat/completions"


def test_settings_reject_non_http_llm_base_url() -> None:
    with pytest.raises(PydanticValidationError):
        _settings(llm_base_url="ftp://example.test/v1")


# --- Security -----------------------------------------------------------------


def test_password_hash_roundtrip() -> None:
    hashed = hash_password("Sup3r-Secret!")
    assert hashed != "Sup3r-Secret!"
    assert verify_password("Sup3r-Secret!", hashed)
    assert not verify_password("wrong-password", hashed)


def test_access_token_roundtrip() -> None:
    settings = _settings()
    claims = decode_token(create_access_token("user-1", settings), settings)
    assert claims["sub"] == "user-1"
    assert claims["type"] == "access"
    assert claims["jti"]


def test_refresh_token_has_refresh_type() -> None:
    settings = _settings()
    claims = decode_token(create_refresh_token("user-1", settings), settings)
    assert claims["type"] == "refresh"


def test_decode_token_rejects_wrong_secret() -> None:
    token = create_access_token("user-1", _settings())
    with pytest.raises(jwt.InvalidSignatureError):
        decode_token(token, _settings(jwt_secret="another-secret"))


# --- Logging ------------------------------------------------------------------


def test_redact_processor_masks_pii() -> None:
    event = {
        "event": "login",
        "email": "a@b.c",
        "authorization": "Bearer xyz",
        "password": "p",
        "nested": {"token": "abc", "ok": 1},
    }
    redacted = redact_processor(None, "info", event)
    assert redacted["email"] == REDACTED
    assert redacted["authorization"] == REDACTED
    assert redacted["password"] == REDACTED
    assert redacted["nested"] == {"token": REDACTED, "ok": 1}
    assert redacted["event"] == "login"


# --- Paths --------------------------------------------------------------------


def test_paths_layout(tmp_path: Path) -> None:
    settings = _settings(
        video_storage_root=tmp_path / "videos",
        video_tmp_root=tmp_path / "tmp",
        video_artifacts_root=tmp_path / "artifacts",
        model_dir=tmp_path / "models",
    )
    paths = build_paths(settings)
    ensure_directories(paths)
    assert paths.storage_root.is_dir()
    assert paths.models_root.is_dir()
    assert paths.video_path("abc123", ".mp4") == tmp_path / "videos" / "abc123.mp4"
    assert paths.frames_dir("job-1") == tmp_path / "tmp" / "job-1" / "frames"
    assert paths.output_path("job-1") == tmp_path / "artifacts" / "job-1.mp4"


# --- SystemHealth adapter -----------------------------------------------------


async def test_system_health_reports_sqlite_db_and_dead_redis() -> None:
    health = SystemHealth(_settings(redis_url="redis://127.0.0.1:1/0", redis_timeout_seconds=0.2))
    try:
        db = await health.check_db()
        assert db.ok is True
        assert "sqlite" in db.detail

        redis_result = await health.check_redis()
        assert redis_result.ok is False

        llm = await health.check_llm()
        assert llm.ok is True
    finally:
        health.close()


async def test_system_health_reports_missing_ffmpeg(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _binary: None)
    health = SystemHealth(_settings())
    try:
        result = await health.check_ffmpeg()
    finally:
        health.close()
    assert result.ok is False
    assert "missing on PATH" in result.detail


async def test_system_health_reports_present_ffmpeg(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda binary: f"C:/tools/{binary}.exe")
    health = SystemHealth(_settings())
    try:
        result = await health.check_ffmpeg()
    finally:
        health.close()
    assert result.ok is True


async def test_system_health_gpu_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def _raise() -> None:
        raise RuntimeError("NVML not found")

    monkeypatch.setattr(pynvml, "nvmlInit", _raise)
    health = SystemHealth(_settings())
    try:
        result = await health.check_gpu()
    finally:
        health.close()
    assert result.ok is False
    assert "NVML not found" in result.detail


async def test_system_health_gpu_available(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeMemory:
        total = 6 * 1024 * 1024 * 1024
        free = 5 * 1024 * 1024 * 1024

    monkeypatch.setattr(pynvml, "nvmlInit", lambda: None)
    monkeypatch.setattr(pynvml, "nvmlShutdown", lambda: None)
    monkeypatch.setattr(pynvml, "nvmlDeviceGetHandleByIndex", lambda _index: object())
    monkeypatch.setattr(pynvml, "nvmlDeviceGetMemoryInfo", lambda _handle: FakeMemory())
    monkeypatch.setattr(pynvml, "nvmlDeviceGetName", lambda _handle: "Fake RTX")
    health = SystemHealth(_settings())
    try:
        result = await health.check_gpu()
    finally:
        health.close()
    assert result.ok is True
    assert "Fake RTX" in result.detail
    assert "total_mb=6144" in result.detail


async def test_system_health_llm_opencode_unreachable() -> None:
    health = SystemHealth(
        _settings(
            llm_adapter="opencode",
            opencode_api_token="test-token",
            llm_base_url="http://127.0.0.1:1/v1",
        )
    )
    try:
        result = await health.check_llm()
    finally:
        health.close()
    assert result.ok is False
