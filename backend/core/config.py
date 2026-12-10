"""Central configuration. Every environment variable used by the backend is declared here."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Runtime settings loaded once from the environment / .env file (fail fast on invalid)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- APP_* ---------------------------------------------------------
    app_name: str = "VSR Platform"
    app_env: Literal["dev", "test", "prod"] = "dev"
    app_version: str = "0.1.0"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_log_level: str = "INFO"

    # --- API_* ---------------------------------------------------------
    api_v1_prefix: str = "/api/v1"

    # --- CORS_* --------------------------------------------------------
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # --- JWT_* ---------------------------------------------------------
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7

    # --- ENCRYPTION_KEY ------------------------------------------------
    encryption_key: str = ""

    # --- REDIS_* -------------------------------------------------------
    redis_url: str = "redis://localhost:6379/0"
    redis_timeout_seconds: float = 2.0
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # --- DB_* ----------------------------------------------------------
    db_url: str = "postgresql+psycopg://vsr:vsr@localhost:5432/vsr"
    db_echo: bool = False

    # --- RATE_LIMIT_* --------------------------------------------------
    rate_limit_login: str = "5/minute"
    rate_limit_upload: str = "3/minute"
    rate_limit_run_job: str = "10/minute"

    # --- MODEL_* -------------------------------------------------------
    model_mode: Literal["real", "mock"] = "mock"
    model_dir: Path = Path("models")
    model_idle_unload_seconds: int = 300
    model_cache_ttl_seconds: int = 300
    # Measured on a GTX 1060 6 GB: 512 is ~16% faster than 256 and peaks at 2567 MB
    # (FP16 is slower and uses more VRAM on Pascal).
    model_default_tile_size: int = 512
    model_default_fp16: bool = True

    # --- VIDEO_* -------------------------------------------------------
    video_storage_root: Path = Path("data/videos")
    video_tmp_root: Path = Path("data/tmp")
    video_artifacts_root: Path = Path("artifacts")
    video_max_size_mb: int = 500
    video_max_duration_seconds: int = 60
    video_ffmpeg_timeout_seconds: int = 300

    # --- GPU_* ---------------------------------------------------------
    gpu_device_index: int = 0
    gpu_vram_limit_mb: int = 5900
    gpu_total_vram_mb: int = 6000
    gpu_worker_concurrency: int = 1

    # --- MLFLOW_* ------------------------------------------------------
    mlflow_tracking_uri: str = ""
    mlflow_enabled: bool = False

    # --- LLM (advisory only) ------------------------------------------
    opencode_api_token: str = ""
    llm_model: str = "deepseek-v4.1-flash-free"
    llm_base_url: str = "https://opencode.ai/inference/openai/v1"
    llm_adapter: Literal["opencode", "fake"] = "opencode"
    llm_timeout_seconds: float = 30.0

    # --- Celery time limits -------------------------------------------
    celery_task_soft_time_limit_seconds: int = 1800
    celery_task_time_limit_seconds: int = 3600

    @property
    def llm_chat_completions_url(self) -> str:
        """Full OpenAI-compatible chat completions URL composed from LLM_BASE_URL."""
        return f"{self.llm_base_url.rstrip('/')}/chat/completions"

    @model_validator(mode="after")
    def _validate_llm_configuration(self) -> Self:
        if self.llm_adapter == "opencode" and not self.opencode_api_token.strip():
            raise ValueError("OPENCODE_API_TOKEN is required unless LLM_ADAPTER='fake'")
        if not self.llm_base_url.startswith(("http://", "https://")):
            raise ValueError("LLM_BASE_URL must be an http(s) URL")
        return self
