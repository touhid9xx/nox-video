"""Uniform error envelope: {"error": {"code", "message", "request_id"}}. No stack traces leak."""

from __future__ import annotations

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.domain.exceptions import DomainError

logger = structlog.get_logger("vsr.errors")

_DOMAIN_STATUS: dict[str, int] = {
    "validation_error": 400,
    "not_found": 404,
    "duplicate_resource": 409,
    "unauthenticated": 401,
    "forbidden": 403,
    "concurrency_conflict": 409,
    "unsupported_media_type": 415,
    "payload_too_large": 413,
    "job_failure": 500,
    "model_load_error": 503,
    "vram_limit": 503,
    "inference_error": 500,
    "video_io_error": 422,
    "llm_advisory_error": 503,
}

_HTTP_CODES: dict[int, str] = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "unprocessable_entity",
    429: "rate_limited",
    500: "internal_error",
    503: "service_unavailable",
}


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "unknown"))


def _envelope(request: Request, *, status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "request_id": _request_id(request)}},
    )


async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    status_code = _DOMAIN_STATUS.get(exc.code, 500)
    logger.warning(
        "domain_error", code=exc.code, message=exc.message, request_id=_request_id(request)
    )
    return _envelope(request, status_code=status_code, code=exc.code, message=exc.message)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = "; ".join(
        f"{'.'.join(str(part) for part in error.get('loc', ()))}: {error.get('msg', 'invalid')}"
        for error in exc.errors()
    )
    return _envelope(
        request,
        status_code=422,
        code="request_validation_error",
        message=details or "Request validation failed",
    )


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = _HTTP_CODES.get(exc.status_code, "http_error")
    message = str(exc.detail) if exc.detail else code.replace("_", " ")
    return _envelope(request, status_code=exc.status_code, code=code, message=message)


async def rate_limit_error_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return _envelope(
        request,
        status_code=429,
        code="rate_limited",
        message=f"Rate limit exceeded: {exc.detail}",
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "unhandled_error", request_id=_request_id(request), error_type=type(exc).__name__
    )
    return _envelope(
        request,
        status_code=500,
        code="internal_error",
        message="An unexpected error occurred.",
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, domain_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RateLimitExceeded, rate_limit_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_error_handler)
