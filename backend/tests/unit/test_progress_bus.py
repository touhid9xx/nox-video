"""Redis progress bus: channel namespace + publish/subscribe roundtrip (fakeredis)."""

from __future__ import annotations

from uuid import uuid4

import fakeredis

from backend.application.ports import ProgressEvent
from backend.domain.value_objects import JobId
from backend.infrastructure.external.redis_pubsub_progress import RedisProgressBus, channel_for


def test_channel_is_namespaced() -> None:
    job_id = JobId(uuid4())
    assert channel_for(job_id) == f"vsr:stream:{job_id}"


async def test_publish_then_subscribe_roundtrip() -> None:
    bus = RedisProgressBus(fakeredis.FakeRedis())
    job_id = JobId(uuid4())
    event = ProgressEvent(event="progress", job_id=str(job_id), status="running", progress=0.5)

    # Subscribe eagerly first: pub/sub has no replay.
    subscription = bus.subscribe(job_id)
    await bus.publish(job_id, event)
    received = await anext(subscription)

    assert received == event
    await subscription.aclose()
    bus.close()
