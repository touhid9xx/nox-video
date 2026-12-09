"""Local filesystem storage: streamed SHA256, magic-byte validation, content-addressed paths."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from uuid import uuid4

from backend.application.ports import IncomingVideo, StoredVideo
from backend.core.config import Settings
from backend.core.paths import build_paths, ensure_directories
from backend.domain.exceptions import (
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
    ValidationError,
)

ALLOWED_EXTENSIONS = frozenset({"mp4", "mkv", "mov"})
_MP4_BRANDS = frozenset({b"isom", b"mp42", b"qt  "})
_MATROSKA_MAGIC = b"\x1aE\xdf\xa3"
_CHUNK_SIZE = 1024 * 1024


def _validate_magic_bytes(header: bytes) -> None:
    """MIME is decided by content, never by the file extension."""
    is_mp4_family = len(header) >= 12 and header[4:8] == b"ftyp" and header[8:12] in _MP4_BRANDS
    is_matroska = header[:4] == _MATROSKA_MAGIC
    if not (is_mp4_family or is_matroska):
        raise UnsupportedMediaTypeError(
            "File content is not a supported video (expected mp4/mov ftyp or mkv EBML magic bytes)"
        )


class LocalVideoStorage:
    """Implements StoragePort. Path layout: {storage_root}/{sha256}.{ext}."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._paths = build_paths(settings)

    async def store(self, incoming: IncomingVideo) -> StoredVideo:
        return await asyncio.to_thread(self._store_sync, incoming)

    async def delete(self, path: Path) -> None:
        await asyncio.to_thread(path.unlink, missing_ok=True)

    def _store_sync(self, incoming: IncomingVideo) -> StoredVideo:
        ensure_directories(self._paths)
        ext = Path(incoming.filename).suffix.lower().lstrip(".")
        if ext not in ALLOWED_EXTENSIONS:
            raise UnsupportedMediaTypeError(
                f"Unsupported extension '{ext}'. Allowed: mp4, mkv, mov"
            )

        max_bytes = self._settings.video_max_size_mb * 1024 * 1024
        temp_path = self._paths.tmp_root / f"upload-{uuid4().hex}.part"
        digest = hashlib.sha256()
        size = 0
        header = b""
        try:
            with temp_path.open("wb") as target:
                while chunk := incoming.stream.read(_CHUNK_SIZE):
                    if not header:
                        header = bytes(chunk[:12])
                    size += len(chunk)
                    if size > max_bytes:
                        raise PayloadTooLargeError(
                            f"File exceeds the {self._settings.video_max_size_mb} MB limit"
                        )
                    digest.update(chunk)
                    target.write(chunk)

            if size == 0:
                raise ValidationError("Uploaded file is empty")
            _validate_magic_bytes(header)

            sha256 = digest.hexdigest()
            destination = self._paths.video_path(sha256, ext)
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                # Content-addressed dedup: identical bytes are already stored.
                temp_path.unlink(missing_ok=True)
            else:
                temp_path.replace(destination)
            return StoredVideo(sha256=sha256, size_bytes=size, path=destination, ext=ext)
        finally:
            temp_path.unlink(missing_ok=True)
