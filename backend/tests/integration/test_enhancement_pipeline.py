"""Enhancement pipeline with MODEL_MODE=mock (bicubic stand-in, no GPU/checkpoint)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from PIL import Image

from backend.application.ports import ModelRegistryPort
from backend.application.use_cases.run_enhancement import RunEnhancement
from backend.composition.container import Container
from backend.core.paths import build_paths
from backend.domain.exceptions import VRAMLimitError
from backend.domain.value_objects import JobStatus, ModelName, VideoStatus
from backend.infrastructure.external.model_registry import ModelRegistry
from backend.tests.factories import make_job, make_video
from backend.tests.fakes import ExplodingModelAdapter, FakeProgressBus, FakeVideoIO

CHECKPOINT = Path(__file__).resolve().parents[3] / "models" / "RealESRGAN_x4plus.pth"


def _build_use_case(
    container: Container, registry: ModelRegistryPort | None = None
) -> RunEnhancement:
    return RunEnhancement(
        job_repo=container.job_repo,
        video_repo=container.video_repo,
        progress_bus=container.progress_bus,
        video_io=container.video_io,
        model_registry=registry or container.model_registry,
        vram_guard=container.vram_guard,
        storage=container.storage,
        paths=build_paths(container.settings),
        model_mode="mock",
        run_repo=container.run_repo,
        quality_metrics=container.quality_metrics,
    )


async def test_mock_pipeline_completes_and_persists_output(container: Container) -> None:
    source = await container.video_repo.add(make_video(status=VideoStatus.PROBED))
    job = await container.job_repo.add(make_job(video_id=source.id))

    await _build_use_case(container).execute(job.id)

    completed = await container.job_repo.get_by_id(job.id)
    assert completed is not None
    assert completed.status is JobStatus.COMPLETED
    assert completed.progress == 1.0
    assert completed.vram_peak_mb == 0
    assert completed.output_video_id is not None

    output = await container.video_repo.get_by_id(completed.output_video_id)
    assert output is not None
    assert Path(output.storage_path).exists()
    assert output.width == source.width * 4

    video_io = container.video_io
    assert isinstance(video_io, FakeVideoIO)
    assert len(video_io.extracted_from) == 1
    assert len(video_io.reassembled_to) == 1

    progress_bus = container.progress_bus
    assert isinstance(progress_bus, FakeProgressBus)
    assert any(event.event == "done" for event in progress_bus.published)


async def test_vram_limit_marks_job_and_unloads_model(container: Container) -> None:
    source = await container.video_repo.add(make_video(status=VideoStatus.PROBED))
    job = await container.job_repo.add(make_job(video_id=source.id))
    adapter = ExplodingModelAdapter(VRAMLimitError("VRAM usage 6000 MB reached the 5900 MB limit"))
    registry = ModelRegistry({ModelName("real_esrgan"): lambda: adapter}, idle_seconds=300)

    with pytest.raises(VRAMLimitError):
        await _build_use_case(container, registry).execute(job.id)

    failed = await container.job_repo.get_by_id(job.id)
    assert failed is not None
    assert failed.status is JobStatus.VRAM_LIMIT
    assert failed.error_message is not None
    assert "5900" in failed.error_message
    assert adapter.unloaded is True


async def test_inference_failure_marks_job_failed(container: Container) -> None:
    source = await container.video_repo.add(make_video(status=VideoStatus.PROBED))
    job = await container.job_repo.add(make_job(video_id=source.id))
    registry = ModelRegistry(
        {ModelName("real_esrgan"): lambda: ExplodingModelAdapter(RuntimeError("boom"))},
        idle_seconds=300,
    )

    with pytest.raises(RuntimeError):
        await _build_use_case(container, registry).execute(job.id)

    failed = await container.job_repo.get_by_id(job.id)
    assert failed is not None
    assert failed.status is JobStatus.FAILED
    assert failed.error_message == "boom"


@pytest.mark.skipif(
    not CHECKPOINT.exists() or os.getenv("MODEL_MODE") != "real",
    reason="real inference test: requires the checkpoint and MODEL_MODE=real",
)
async def test_real_realesrgan_inference(tmp_path: Path) -> None:
    import torch

    from backend.infrastructure.drivers.model_realesrgan import RealEsrganAdapter
    from backend.infrastructure.external.vram_guard import NvmlVramGuard
    from backend.tests.fakes import make_settings

    if not torch.cuda.is_available():
        pytest.skip("CUDA is not available")

    settings = make_settings(model_dir=CHECKPOINT.parent, model_default_tile_size=256)
    adapter = RealEsrganAdapter(settings, NvmlVramGuard(limit_mb=5900))
    await adapter.load()
    try:
        frames_dir = tmp_path / "frames"
        frames_dir.mkdir()
        Image.new("RGB", (64, 36), (120, 40, 40)).save(frames_dir / "frame_00000001.png")
        output_dir = tmp_path / "enhanced"

        processed = adapter.enhance_frames(frames_dir, output_dir, lambda _p, _t: None)

        assert processed == 1
        with Image.open(output_dir / "frame_00000001.png") as image:
            assert image.size == (256, 144)
    finally:
        await adapter.unload()
