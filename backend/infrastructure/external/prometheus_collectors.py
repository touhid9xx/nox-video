"""Custom Prometheus metrics.

Quality gauges are exposed by the API through a DB-backed collector (the values are
produced by the worker process, so in-process gauges would never reach the API's
/metrics). Model cache counters are worker-local.
"""

from __future__ import annotations

from collections.abc import Iterable

from prometheus_client import Counter
from prometheus_client.core import GaugeMetricFamily
from prometheus_client.registry import REGISTRY
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from backend.infrastructure.repositories.sqlalchemy_enhancement_run import EnhancementRunModel
from backend.infrastructure.repositories.sqlalchemy_job import JobModel

MODEL_CACHE_HITS = Counter("model_cache_hit_total", "Model cache hits", ["model"])
MODEL_CACHE_MISSES = Counter("model_cache_miss_total", "Model cache misses", ["model"])


def observe_model_cache(model: str, *, hit: bool) -> None:
    (MODEL_CACHE_HITS if hit else MODEL_CACHE_MISSES).labels(model=model).inc()


class EnhancementQualityCollector:
    """Reads the latest PSNR/SSIM per model from enhancement_runs at scrape time."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def collect(self) -> Iterable[GaugeMetricFamily]:
        statement = (
            select(JobModel.model_name, EnhancementRunModel.psnr, EnhancementRunModel.ssim)
            .join(JobModel, EnhancementRunModel.job_id == JobModel.id)
            .order_by(EnhancementRunModel.finished_at.desc())
        )
        try:
            with self._session_factory() as session:
                rows = list(session.execute(statement))
        except SQLAlchemyError:
            # Metrics must never break app startup or a scrape (e.g. tables not migrated yet).
            rows = []

        latest: dict[str, tuple[float, float]] = {}
        for model_name, psnr, ssim in rows:
            if model_name in latest or psnr is None or ssim is None:
                continue
            latest[model_name] = (float(psnr), float(ssim))

        psnr_family = GaugeMetricFamily(
            "quality_psnr", "PSNR of the latest enhancement per model", labels=["model"]
        )
        ssim_family = GaugeMetricFamily(
            "quality_ssim", "SSIM of the latest enhancement per model", labels=["model"]
        )
        for model_name, (psnr, ssim) in latest.items():
            psnr_family.add_metric([model_name], psnr)
            ssim_family.add_metric([model_name], ssim)
        yield psnr_family
        yield ssim_family


_registered_collector: EnhancementQualityCollector | None = None


def register_quality_collector(session_factory: sessionmaker[Session]) -> None:
    """Register (or replace) the DB-backed quality collector on the default registry."""
    global _registered_collector
    if _registered_collector is not None:
        REGISTRY.unregister(_registered_collector)
    _registered_collector = EnhancementQualityCollector(session_factory)
    REGISTRY.register(_registered_collector)
