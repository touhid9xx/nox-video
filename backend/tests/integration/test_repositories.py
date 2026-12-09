"""Repository CRUD, mapping, uniqueness and filtering against SQLite in-memory."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest

from backend.domain.exceptions import DuplicateResourceError
from backend.domain.value_objects import JobId, JobStatus, VideoId, VideoStatus
from backend.infrastructure.repositories.sqlalchemy_audit import SqlAlchemyAuditLogRepository
from backend.infrastructure.repositories.sqlalchemy_comparison_report import (
    SqlAlchemyComparisonReportRepository,
)
from backend.infrastructure.repositories.sqlalchemy_enhancement_run import (
    SqlAlchemyEnhancementRunRepository,
)
from backend.infrastructure.repositories.sqlalchemy_job import SqlAlchemyJobRepository
from backend.infrastructure.repositories.sqlalchemy_model_profile import (
    SqlAlchemyModelProfileRepository,
)
from backend.infrastructure.repositories.sqlalchemy_user import SqlAlchemyUserRepository
from backend.infrastructure.repositories.sqlalchemy_video import SqlAlchemyVideoRepository
from backend.tests.factories import (
    make_audit_log,
    make_comparison_report,
    make_enhancement_run,
    make_job,
    make_model_profile,
    make_user,
    make_video,
)


async def test_user_repository_roundtrip(user_repo: SqlAlchemyUserRepository) -> None:
    user = await user_repo.add(make_user("direct@example.com"))
    fetched = await user_repo.get_by_email("Direct@Example.com")
    assert fetched is not None
    assert fetched.id == user.id


async def test_video_repository_crud(video_repo: SqlAlchemyVideoRepository) -> None:
    video = await video_repo.add(make_video())

    fetched = await video_repo.get_by_id(video.id)
    assert fetched is not None
    assert fetched.sha256 == video.sha256

    by_hash = await video_repo.get_by_sha256(video.sha256)
    assert by_hash is not None
    assert by_hash.id == video.id

    probed = replace(fetched, status=VideoStatus.PROBED, width=1920, height=1080)
    updated = await video_repo.update(probed)
    assert updated.status is VideoStatus.PROBED
    assert updated.width == 1920

    listed = await video_repo.list(status=VideoStatus.PROBED)
    assert [item.id for item in listed] == [video.id]


async def test_video_repository_rejects_duplicate_sha256(
    video_repo: SqlAlchemyVideoRepository,
) -> None:
    video = await video_repo.add(make_video())
    with pytest.raises(DuplicateResourceError):
        await video_repo.add(make_video(sha256=video.sha256))


async def test_job_repository_unique_triple_and_listing(job_repo: SqlAlchemyJobRepository) -> None:
    video_id = VideoId(uuid4())
    job = await job_repo.add(make_job(video_id=video_id))

    same = await job_repo.get_by_triple(video_id, job.model_name, job.config_hash)
    assert same is not None
    assert same.id == job.id

    with pytest.raises(DuplicateResourceError):
        await job_repo.add(
            make_job(video_id=video_id, model_name=job.model_name, config_hash=job.config_hash)
        )

    jobs = await job_repo.list_by_video(video_id)
    assert [item.id for item in jobs] == [job.id]


async def test_model_profile_repository_upsert_by_name(
    model_profile_repo: SqlAlchemyModelProfileRepository,
) -> None:
    profile = make_model_profile()
    created = await model_profile_repo.upsert(profile)
    assert created.name == profile.name
    assert created.default_tile_size == 256

    updated = await model_profile_repo.upsert(replace(profile, default_tile_size=512))
    assert updated.default_tile_size == 512

    all_profiles = await model_profile_repo.list_all()
    assert len(all_profiles) == 1


async def test_enhancement_run_is_unique_per_job(
    run_repo: SqlAlchemyEnhancementRunRepository,
) -> None:
    job_id = JobId(uuid4())
    run = await run_repo.add(make_enhancement_run(job_id))

    fetched = await run_repo.get_by_job(job_id)
    assert fetched is not None
    assert fetched.id == run.id

    with pytest.raises(DuplicateResourceError):
        await run_repo.add(make_enhancement_run(job_id))


async def test_comparison_report_roundtrip(
    report_repo: SqlAlchemyComparisonReportRepository,
) -> None:
    report = await report_repo.add(make_comparison_report())

    fetched = await report_repo.get_by_id(report.id)
    assert fetched is not None
    assert fetched.job_ids == report.job_ids

    recent = await report_repo.list_recent()
    assert recent[0].id == report.id


async def test_audit_log_append_and_list(audit_repo: SqlAlchemyAuditLogRepository) -> None:
    entry = await audit_repo.add(make_audit_log())

    recent = await audit_repo.list_recent()
    assert recent[0].id == entry.id
    assert recent[0].before == entry.before
    assert recent[0].after == entry.after


async def test_job_status_roundtrip_through_update(job_repo: SqlAlchemyJobRepository) -> None:
    job = await job_repo.add(make_job())
    job.status = JobStatus.RUNNING
    job.progress = 0.25

    updated = await job_repo.update(job)
    assert updated.status is JobStatus.RUNNING
    assert updated.progress == 0.25
