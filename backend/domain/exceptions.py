"""Domain exception hierarchy. Mapped to HTTP status codes in interfaces/errors.py."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for all domain failures."""

    code: str = "domain_error"
    default_message: str = "A domain error occurred."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class ValidationError(DomainError):
    code = "validation_error"
    default_message = "Invalid input."


class ResourceNotFoundError(DomainError):
    code = "not_found"
    default_message = "Resource not found."


class DuplicateResourceError(DomainError):
    code = "duplicate_resource"
    default_message = "Resource already exists."


class ConcurrencyConflictError(DomainError):
    code = "concurrency_conflict"
    default_message = "The resource was modified by another operation."


class UnsupportedMediaTypeError(ValidationError):
    code = "unsupported_media_type"
    default_message = "Unsupported media type."


class PayloadTooLargeError(ValidationError):
    code = "payload_too_large"
    default_message = "Payload is too large."


class AuthenticationError(DomainError):
    code = "unauthenticated"
    default_message = "Authentication required."


class AuthorizationError(DomainError):
    code = "forbidden"
    default_message = "You are not allowed to perform this action."


class JobFailure(DomainError):
    code = "job_failure"
    default_message = "Job failed."


class ModelLoadError(DomainError):
    code = "model_load_error"
    default_message = "Model could not be loaded."


class VRAMLimitError(JobFailure):
    code = "vram_limit"
    default_message = "VRAM limit exceeded."


class InferenceError(DomainError):
    code = "inference_error"
    default_message = "Inference failed."


class VideoIOError(DomainError):
    code = "video_io_error"
    default_message = "Video I/O failed."


class LLMAdvisoryError(DomainError):
    code = "llm_advisory_error"
    default_message = "LLM advisory service failed."
