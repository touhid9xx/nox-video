"""Dashboard routes: KPI snapshot."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from backend.application.ports import KpiRepositoryPort
from backend.application.use_cases.query_kpis import QueryKpis
from backend.domain.entities import User
from backend.interfaces.deps import get_current_user, get_kpi_repo
from backend.interfaces.schemas.dashboard import KpiResponse

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

CurrentUser = Annotated[User, Depends(get_current_user)]
KpiRepo = Annotated[KpiRepositoryPort, Depends(get_kpi_repo)]


def get_query_kpis(kpi_repo: KpiRepo) -> QueryKpis:
    return QueryKpis(kpi_repo=kpi_repo)


QueryKpisDep = Annotated[QueryKpis, Depends(get_query_kpis)]


@router.get("/kpis", response_model=KpiResponse, summary="Dashboard KPIs")
async def get_kpis(current_user: CurrentUser, use_case: QueryKpisDep) -> KpiResponse:
    snapshot = await use_case.execute()
    return KpiResponse(
        videos_total=snapshot.videos_total,
        jobs_completed=snapshot.jobs_completed,
        avg_latency_seconds=snapshot.avg_latency_seconds,
        avg_psnr=snapshot.avg_psnr,
        top_model_by_psnr=snapshot.top_model_by_psnr,
    )
