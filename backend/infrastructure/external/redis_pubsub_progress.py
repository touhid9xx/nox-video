"""Redis pub/sub progress bus (channel vsr:stream:<job_id>) with SSE heartbeats."""

from __future__ import annotations

import json
import time
from dataclasses import asdict

import redis

from backend.application.ports import ProgressEvent
from backend.domain.value_objects import JobId

CHANNEL_PREFIX = "vsr:stream"
HEARTBEAT_SECONDS = 15.0
_READ_TIMEOUT_SECONDS = 1.0


def channel_for(job_id: JobId) -> str:
    return f"{CHANNEL_PREFIX}:{job_id}"


class _RedisSubscription:
    """Async iterator that subscribes eagerly (so no message is lost after subscribe())."""

    def __init__(self, client: redis.Redis, job_id: JobId) -> None:
        self._job_id = job_id
        self._pubsub = client.pubsub()
        self._pubsub.subscribe(channel_for(job_id))
        self._last_message = time.monotonic()
        self._closed = False

    def __aiter__(self) -> _RedisSubscription:
        return self

    async def __anext__(self) -> ProgressEvent:
        # Blocking redis read with a short timeout; acceptable for the single-node dev app.
        while True:
            message = self._pubsub.get_message(
                ignore_subscribe_messages=True, timeout=_READ_TIMEOUT_SECONDS
            )
            if message is None:
                if time.monotonic() - self._last_message >= HEARTBEAT_SECONDS:
                    self._last_message = time.monotonic()
                    return ProgressEvent(event="heartbeat", job_id=str(self._job_id))
                continue
            if message.get("type") != "message":
                continue
            self._last_message = time.monotonic()
            data = message["data"]
            if isinstance(data, bytes):
                data = data.decode()
            return ProgressEvent(**json.loads(data))

    async def aclose(self) -> None:
        if not self._closed:
            self._closed = True
            self._pubsub.close()


class RedisProgressBus:
    """Implements ProgressBusPort on top of Redis pub/sub."""

    def __init__(self, client: redis.Redis) -> None:
        self._client = client

    async def publish(self, job_id: JobId, event: ProgressEvent) -> None:
        self._client.publish(channel_for(job_id), json.dumps(asdict(event)))

    def subscribe(self, job_id: JobId) -> _RedisSubscription:
        return _RedisSubscription(self._client, job_id)

    def close(self) -> None:
        self._client.close()
