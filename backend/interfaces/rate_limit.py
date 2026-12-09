"""Shared slowapi limiter.

The per-route limit strings are configured from Settings at app creation
(`configure_rate_limits`) while the decorators only reference the callables.
"""

from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

_rate_limits: dict[str, str] = {
    "login": "5/minute",
    "upload": "3/minute",
    "run_job": "10/minute",
}


def configure_rate_limits(*, login: str, upload: str, run_job: str) -> None:
    _rate_limits.update(login=login, upload=upload, run_job=run_job)


def login_rate_limit() -> str:
    return _rate_limits["login"]


def upload_rate_limit() -> str:
    return _rate_limits["upload"]


def run_job_rate_limit() -> str:
    return _rate_limits["run_job"]
