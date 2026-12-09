"""Reports routes: recent comparison reports."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend.application.ports import ComparisonReportRepositoryPort
from backend.domain.entities import User
from backend.interfaces.deps import get_comparison_report_repo, get_current_user
from backend.interfaces.schemas.compare import ComparisonReportResponse

router = APIRouter(prefix="/reports", tags=["reports"])

CurrentUser = Annotated[User, Depends(get_current_user)]
ReportRepo = Annotated[ComparisonReportRepositoryPort, Depends(get_comparison_report_repo)]


@router.get("", response_model=list[ComparisonReportResponse], summary="List recent reports")
async def list_reports(
    current_user: CurrentUser,
    report_repo: ReportRepo,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[ComparisonReportResponse]:
    reports = await report_repo.list_recent(limit=limit)
    return [ComparisonReportResponse.model_validate(report) for report in reports]
