"""EnqueueJob: idempotency on (video_id, model_name, config_hash) and guards."""

from __future__ import annotations

from uuid import uuid4

import pytest

from backend.application.use_cases.enqueue_job import EnqueueJob, compute_config_hash
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import ModelName, VideoId, VideoStatus
from backend.tests.factories import make_video
from backend.tests.fakes import FakeJobQueue, FakeJobRepository, FakeVideoRepository


def _use_case() -> tuple[EnqueueJob, FakeJobQueue, FakeVideoRepository]:
    video_repo = FakeVideoRepository()
    job_repo = FakeJobRepository()
    queue = FakeJobQueue()
    use_case = EnqueueJob(job_repo=job_repo, video_repo=video_repo, job_queue=queue)
    return use_case, queue, video_repo


def test_config_hash_is_order_independent() -> None:
    assert compute_config_hash({"a": 1, "b": [2, 3]}) == compute_config_hash({"b": [2, 3], "a": 1})


async def test_enqueue_is_idempotent_on_triple() -> None:
    use_case, queue, video_repo = _use_case()
    video = await video_repo.add(make_video())

    first = await use_case.execute(video.id, ModelName("real_esrgan"), {"tile": 256, "fp16": True})
    second = await use_case.execute(video.id, ModelName("real_esrgan"), {"fp16": True, "tile": 256})

    assert first.id == second.id
    assert queue.enqueued == [first.id]


async def test_different_config_creates_a_new_job() -> None:
    use_case, queue, video_repo = _use_case()
    video = await video_repo.add(make_video())

    first = await use_case.execute(video.id, ModelName("real_esrgan"), {"tile": 256})
    second = await use_case.execute(video.id, ModelName("real_esrgan"), {"tile": 512})

    assert first.id != second.id
    assert queue.enqueued == [first.id, second.id]


async def test_enqueue_unknown_video_raises() -> None:
    use_case, _queue, _video_repo = _use_case()
    with pytest.raises(ResourceNotFoundError):
        await use_case.execute(VideoId(uuid4()), ModelName("edvr"), {})


async def test_enqueue_deleted_video_raises() -> None:
    use_case, _queue, video_repo = _use_case()
    video = await video_repo.add(make_video(status=VideoStatus.DELETED))
    with pytest.raises(ResourceNotFoundError):
        await use_case.execute(video.id, ModelName("edvr"), {})
