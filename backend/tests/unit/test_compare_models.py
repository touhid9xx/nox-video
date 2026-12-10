"""Quality metrics math (synthetic frames), compare use case and Prometheus collector."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest
from PIL import Image

from backend.application.use_cases.compare_models import CompareModels
from backend.application.use_cases.enqueue_job import EnqueueJob
from backend.composition.container import Container
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import JobStatus, ModelName, VideoId
from backend.infrastructure.external.prometheus_collectors import EnhancementQualityCollector
from backend.infrastructure.external.quality_metrics import SkimageQualityMetrics
from backend.tests.factories import make_enhancement_run, make_job, make_video
from backend.tests.fakes import FakeJobQueue

SCALE = 2


def _pattern(index: int) -> Image.Image:
    """Deterministic textured frame (solid colors would make PSNR/SSIM degenerate)."""
    width, height = 16, 12
    array = np.zeros((height, width, 3), dtype=np.uint8)
    array[:, :, 0] = (np.arange(width)[None, :] * 16 + index * 5) % 255
    array[:, :, 1] = (np.arange(height)[:, None] * 20) % 255
    array[:, :, 2] = (np.arange(width)[None, :] + np.arange(height)[:, None]) * 7 % 255
    return Image.fromarray(array)


def _write_frames(source_dir: Path, enhanced_dir: Path, *, nearest: bool) -> None:
    source_dir.mkdir(parents=True, exist_ok=True)
    enhanced_dir.mkdir(parents=True, exist_ok=True)
    for index in range(1, 3):
        image = _pattern(index)
        image.save(source_dir / f"frame_{index:08d}.png")
        resampling = Image.Resampling.NEAREST if nearest else Image.Resampling.BICUBIC
        image.resize((16 * SCALE, 12 * SCALE), resampling).save(
            enhanced_dir / f"frame_{index:08d}.png"
        )


def test_psnr_ssim_perfect_bicubic_match_is_clamped(
    quality_metrics: SkimageQualityMetrics, tmp_path: Path
) -> None:
    _write_frames(tmp_path / "src", tmp_path / "enh", nearest=False)

    metrics = quality_metrics.compute(
        tmp_path / "src", tmp_path / "enh", scale=SCALE, model_name=ModelName("real_esrgan")
    )

    assert metrics.psnr == 100.0  # infinite PSNR is clamped
    assert metrics.ssim == pytest.approx(1.0)


def test_nearest_upscale_scores_worse(
    quality_metrics: SkimageQualityMetrics, tmp_path: Path
) -> None:
    _write_frames(tmp_path / "src", tmp_path / "enh", nearest=True)

    metrics = quality_metrics.compute(
        tmp_path / "src", tmp_path / "enh", scale=SCALE, model_name=ModelName("edvr")
    )

    assert 0 < metrics.psnr < 100
    assert 0 < metrics.ssim < 1


def test_sampling_spreads_across_the_clip(
    quality_metrics: SkimageQualityMetrics, tmp_path: Path
) -> None:
    source_dir = tmp_path / "src"
    enhanced_dir = tmp_path / "enh"
    source_dir.mkdir()
    enhanced_dir.mkdir()
    for index in range(10):
        image = _pattern(index + 1)
        image.save(source_dir / f"frame_{index + 1:08d}.png")
        # Everything is a perfect bicubic match except the LAST frame, which is
        # degraded. First-N sampling would never see it and would report ~100 dB.
        if index == 9:
            enhanced = Image.new("RGB", (16 * SCALE, 12 * SCALE), (0, 0, 0))
        else:
            enhanced = image.resize((16 * SCALE, 12 * SCALE), Image.Resampling.BICUBIC)
        enhanced.save(enhanced_dir / f"frame_{index + 1:08d}.png")

    metrics = quality_metrics.compute(
        source_dir, enhanced_dir, scale=SCALE, model_name=ModelName("real_esrgan")
    )

    assert metrics.psnr < 100  # the degraded last frame was sampled


def test_missing_enhanced_frames_return_zero(
    quality_metrics: SkimageQualityMetrics, tmp_path: Path
) -> None:
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    Image.new("RGB", (8, 8)).save(source_dir / "frame_00000001.png")

    metrics = quality_metrics.compute(
        source_dir, tmp_path / "missing", scale=SCALE, model_name=ModelName("swinir")
    )

    assert metrics.psnr == 0.0
    assert metrics.ssim == 0.0


async def test_compare_models_enqueues_each_model_once(container: Container) -> None:
    video = await container.video_repo.add(make_video())
    enqueue = EnqueueJob(
        job_repo=container.job_repo,
        video_repo=container.video_repo,
        job_queue=container.job_queue,
    )
    use_case = CompareModels(
        video_repo=container.video_repo,
        report_repo=container.report_repo,
        enqueue_job=enqueue,
    )

    report = await use_case.execute(
        video.id,
        [ModelName("real_esrgan"), ModelName("edvr"), ModelName("real_esrgan")],
        {"tile": 256},
    )

    assert len(report.job_ids) == 2  # duplicate model de-duplicated
    queue = container.job_queue
    assert isinstance(queue, FakeJobQueue)
    assert len(queue.enqueued) == 2

    stored = await container.report_repo.get_by_id(report.id)
    assert stored is not None
    assert stored.job_ids == report.job_ids


async def test_compare_models_unknown_video_raises(container: Container) -> None:
    enqueue = EnqueueJob(
        job_repo=container.job_repo,
        video_repo=container.video_repo,
        job_queue=container.job_queue,
    )
    use_case = CompareModels(
        video_repo=container.video_repo, report_repo=container.report_repo, enqueue_job=enqueue
    )

    with pytest.raises(ResourceNotFoundError):
        await use_case.execute(VideoId(uuid4()), [ModelName("edvr")], {})


async def test_quality_collector_exposes_latest_run_per_model(container: Container) -> None:
    job = await container.job_repo.add(make_job())
    run = replace(make_enhancement_run(job.id), psnr=30.5, ssim=0.91)
    await container.run_repo.add(run)

    job.status = JobStatus.COMPLETED
    job.vram_peak_mb = 499
    job.latency_seconds = 5.4
    await container.job_repo.update(job)

    collector = EnhancementQualityCollector(container.database.session_factory)
    families = {family.name: family for family in collector.collect()}

    assert families["quality_psnr"].samples[0].labels["model"] == "real_esrgan"
    assert families["quality_psnr"].samples[0].value == pytest.approx(30.5)
    assert families["quality_ssim"].samples[0].value == pytest.approx(0.91)
    assert families["vram_peak_mb"].samples[0].value == pytest.approx(499)
    assert families["job_latency_seconds"].samples[0].value == pytest.approx(5.4)
    assert families["jobs_completed_total"].samples[0].value == pytest.approx(1)
