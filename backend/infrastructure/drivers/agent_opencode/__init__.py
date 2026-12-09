"""OpenCode OpenAI-compatible LLM adapter (advisory only) + deterministic fake."""

from __future__ import annotations

import asyncio
import json
import random
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import httpx
from pybreaker import CircuitBreaker, CircuitBreakerError
from pydantic import ValidationError

from backend.application.ports import ModelSuggestion, VideoCharacteristics
from backend.core.config import Settings
from backend.core.logging import get_logger
from backend.domain.exceptions import LLMAdvisoryError

log = get_logger("vsr.agent_opencode")

PROMPT_VERSION = "model_select_v1"
_MAX_ATTEMPTS = 3
_TEMPERATURE = 0


def mask_url(url: str) -> str:
    """Only scheme + host are logged (never paths/query with possible secrets)."""
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}/…"


def _prompts_dir() -> Path:
    candidates = (
        Path.cwd() / "agent" / "prompts",
        Path(__file__).resolve().parents[4] / "agent" / "prompts",
    )
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    raise LLMAdvisoryError("agent/prompts not found (run from the repository root)")


def load_prompt(name: str) -> str:
    prompts_dir = _prompts_dir()
    registry: dict[str, dict[str, Any]] = json.loads(
        (prompts_dir / "registry.json").read_text(encoding="utf-8")
    )
    entry = registry.get(name)
    if entry is None:
        raise LLMAdvisoryError(f"Prompt '{name}' is not registered in registry.json")
    return (prompts_dir / str(entry["file"])).read_text(encoding="utf-8")


def _backoff_delay(attempt: int) -> float:
    exponential = min(8.0, 0.5 * (2.0**attempt))
    jitter = random.uniform(0.0, 0.25)
    return exponential + jitter


def _parse_suggestion(content: str) -> ModelSuggestion:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[len("json") :]
    return ModelSuggestion.model_validate_json(text.strip())


class OpenCodeLlmAdapter:
    """Implements LlmPort against the OpenCode OpenAI-compatible endpoint.

    httpx + pybreaker (3 failures -> open for 60 s), 3 attempts with exponential
    backoff. Output is validated against ModelSuggestion before it is returned.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
    ) -> None:
        self._settings = settings
        self._client = httpx.AsyncClient(
            timeout=settings.llm_timeout_seconds,
            transport=transport,
            headers={
                "Authorization": f"Bearer {settings.opencode_api_token}",
                "Content-Type": "application/json",
            },
        )
        self._breaker = breaker or CircuitBreaker(fail_max=3, reset_timeout=60)
        self._sleep = sleep or asyncio.sleep
        self._prompt = load_prompt(PROMPT_VERSION)

    async def aclose(self) -> None:
        await self._client.aclose()

    def _payload(self, characteristics: VideoCharacteristics) -> dict[str, Any]:
        user_content = json.dumps(asdict(characteristics), sort_keys=True)
        return {
            "model": self._settings.llm_model,
            "messages": [
                {"role": "system", "content": self._prompt},
                {"role": "user", "content": f"<user_input>{user_content}</user_input>"},
            ],
            "temperature": _TEMPERATURE,
            "max_tokens": 400,
            "stream": False,
        }

    async def suggest_model(self, characteristics: VideoCharacteristics) -> ModelSuggestion:
        payload = self._payload(characteristics)
        log.info(
            "llm_request",
            prompt_version=PROMPT_VERSION,
            llm_model=self._settings.llm_model,
            temperature=_TEMPERATURE,
            llm_base_url=mask_url(self._settings.llm_base_url),
            adapter="opencode",
        )

        last_error: Exception | None = None
        for attempt in range(_MAX_ATTEMPTS):
            try:
                # calling() keeps the breaker's failure accounting around the await
                # (pybreaker's call_async needs tornado, which we deliberately avoid).
                with self._breaker.calling():
                    content = await self._request_content(payload)
                return _parse_suggestion(content)
            except CircuitBreakerError as exc:
                raise LLMAdvisoryError("LLM circuit breaker is open") from exc
            except (
                httpx.HTTPError,
                LLMAdvisoryError,
                ValidationError,
                json.JSONDecodeError,
            ) as exc:
                last_error = exc
                log.warning("llm_attempt_failed", attempt=attempt + 1, error=str(exc))
                if attempt + 1 < _MAX_ATTEMPTS:
                    await self._sleep(_backoff_delay(attempt))
        raise LLMAdvisoryError(f"LLM advisory failed after {_MAX_ATTEMPTS} attempts: {last_error}")

    async def _request_content(self, payload: dict[str, Any]) -> str:
        response = await self._client.post(self._settings.llm_chat_completions_url, json=payload)
        response.raise_for_status()
        body = response.json()
        choices = body.get("choices") or []
        if not choices:
            raise LLMAdvisoryError("LLM response has no choices")
        content = choices[0].get("message", {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMAdvisoryError("LLM response has no message content")
        return content


class FakeLlmAdapter:
    """Deterministic LLM_ADAPTER=fake (no network, no token)."""

    async def suggest_model(self, characteristics: VideoCharacteristics) -> ModelSuggestion:
        pixels = characteristics.width * characteristics.height
        model: Literal["real_esrgan", "edvr"] = (
            "edvr" if characteristics.duration_seconds > 30 else "real_esrgan"
        )
        return ModelSuggestion(
            model=model,
            tile=256 if pixels <= 1280 * 720 else 128,
            fp16=False,
            reason=(
                f"fake adapter: {characteristics.width}x{characteristics.height}"
                f"@{characteristics.fps:.1f}fps"
            ),
        )

    async def aclose(self) -> None:
        return None
