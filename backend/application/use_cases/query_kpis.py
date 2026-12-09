"""Use case: read the dashboard KPI snapshot."""

from __future__ import annotations

from dataclasses import dataclass

from backend.application.ports import KpiRepositoryPort, KpiSnapshot


@dataclass
class QueryKpis:
    kpi_repo: KpiRepositoryPort

    async def execute(self) -> KpiSnapshot:
        return await self.kpi_repo.snapshot()
