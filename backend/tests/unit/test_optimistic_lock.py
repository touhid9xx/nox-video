"""Optimistic locking on the job aggregate (version_id_col + explicit version check)."""

from __future__ import annotations

import pytest

from backend.domain.exceptions import ConcurrencyConflictError
from backend.domain.value_objects import JobStatus
from backend.infrastructure.repositories.sqlalchemy_job import SqlAlchemyJobRepository
from backend.tests.factories import make_job


async def test_update_bumps_version_and_persists(job_repo: SqlAlchemyJobRepository) -> None:
    job = await job_repo.add(make_job())

    job.progress = 0.75
    updated = await job_repo.update(job)

    assert updated.progress == 0.75
    assert updated.version == job.version + 1

    reloaded = await job_repo.get_by_id(job.id)
    assert reloaded is not None
    assert reloaded.progress == 0.75


async def test_stale_update_is_rejected(job_repo: SqlAlchemyJobRepository) -> None:
    job = await job_repo.add(make_job())

    first = await job_repo.get_by_id(job.id)
    second = await job_repo.get_by_id(job.id)
    assert first is not None
    assert second is not None
    assert first.version == second.version

    first.status = JobStatus.RUNNING
    await job_repo.update(first)

    second.status = JobStatus.COMPLETED
    with pytest.raises(ConcurrencyConflictError):
        await job_repo.update(second)

    # The first writer's state survived; the stale write was rejected.
    reloaded = await job_repo.get_by_id(job.id)
    assert reloaded is not None
    assert reloaded.status is JobStatus.RUNNING
