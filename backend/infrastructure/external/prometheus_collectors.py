"""Custom Prometheus metrics.

The API exposes worker-produced values through DB-backed collectors (the worker
process has no scrape endpoint). Model cache counters are worker-local.
"""

from __future__ import annotations

from collections.abc import Iterable

from prometheus_client import Counter
from prometheus_client.core import GaugeMetricFamily
from prometheus_client.registry import REGISTRY
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from backend.domain.value_objects import JobStatus
from backend.infrastructure.repositories.sqlalchemy_enhancement_run import EnhancementRunModel
from backend.infrastructure.repositories.sqlalchemy_job import JobModel

MODEL_CACHE_HITS = Counter("model_cache_hit_total", "Model cache hits", ["model"])
MODEL_CACHE_MISSES = Counter("model_cache_miss_total", "Model cache misses", ["model"])


def observe_model_cache(model: str, *, hit: bool) -> None:
    (MODEL_CACHE_HITS if hit else MODEL_CACHE_MISSES).labels(model=model).inc()


class EnhancementQualityCollector:
    """Exposes per-model quality/cost from the DB at scrape time."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def _load(
        self,
    ) -> tuple[dict[str, tuple[float, float]], list[tuple[str, int | None, float | None, str]]]:
        quality_statement = (
            select(JobModel.model_name, EnhancementRunModel.psnr, EnhancementRunModel.ssim)
            .join(JobModel, EnhancementRunModel.job_id == JobModel.id)
            .order_by(EnhancementRunModel.finished_at.desc())
        )
        jobs_statement = select(
            JobModel.model_name,
            JobModel.vram_peak_mb,
            JobModel.latency_seconds,
            JobModel.status,
        ).order_by(JobModel.enqueued_at.desc())
        try:
            with self._session_factory() as session:
                quality_rows = list(session.execute(quality_statement))
                job_rows = [
                    (str(model_name), vram_peak, latency, str(status))
                    for model_name, vram_peak, latency, status in session.execute(jobs_statement)
                ]
        except SQLAlchemyError:
            # Metrics must never break startup or a scrape (e.g. tables not migrated yet).
            return {}, []

        latest_quality: dict[str, tuple[float, float]] = {}
        for model_name, psnr, ssim in quality_rows:
            if model_name in latest_quality or psnr is None or ssim is None:
                continue
            latest_quality[model_name] = (float(psnr), float(ssim))
        return latest_quality, job_rows

    def collect(self) -> Iterable[GaugeMetricFamily]:
        latest_quality, job_rows = self._load()

        psnr_family = GaugeMetricFamily(
            "quality_psnr", "PSNR of the latest enhancement per model", labels=["model"]
        )
        ssim_family = GaugeMetricFamily(
            "quality_ssim", "SSIM of the latest enhancement per model", labels=["model"]
        )
        for model_name, (psnr, ssim) in latest_quality.items():
            psnr_family.add_metric([model_name], psnr)
            ssim_family.add_metric([model_name], ssim)

        vram_family = GaugeMetricFamily(
            "vram_peak_mb", "VRAM peak of the latest job per model", labels=["model"]
        )
        latency_family = GaugeMetricFamily(
            "job_latency_seconds", "Latency of the latest job per model", labels=["model"]
        )
        completed_family = GaugeMetricFamily(
            "jobs_completed_total", "Completed jobs per model", labels=["model"]
        )

        seen_vram: set[str] = set()
        seen_latency: set[str] = set()
        completed: dict[str, int] = {}
        for model_name, vram_peak, latency, status in job_rows:
            if status == JobStatus.COMPLETED.value:
                completed[model_name] = completed.get(model_name, 0) + 1
            if vram_peak is not None and model_name not in seen_vram:
                vram_family.add_metric([model_name], float(vram_peak))
                seen_vram.add(model_name)
            if latency is not None and model_name not in seen_latency:
                latency_family.add_metric([model_name], float(latency))
                seen_latency.add(model_name)
        for model_name, count in completed.items():
            completed_family.add_metric([model_name], float(count))

        yield psnr_family
        yield ssim_family
        yield vram_family
        yield latency_family
        yield completed_family


_registered_collector: EnhancementQualityCollector | None = None


def register_quality_collector(session_factory: sessionmaker[Session]) -> None:
    """Register (or replace) the DB-backed collector on the default registry."""
    global _registered_collector
    if _registered_collector is not None:
        REGISTRY.unregister(_registered_collector)
    _registered_collector = EnhancementQualityCollector(session_factory)
    REGISTRY.register(_registered_collector)
