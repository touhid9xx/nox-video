import { z } from "zod";

import { apiFetch } from "@/lib/api/client";
import {
  comparisonReportSchema,
  modelMetricsSchema,
  type ComparisonReport,
  type ModelMetrics,
} from "@/lib/schemas/compare";

export function listReports(limit = 20, token?: string | null): Promise<ComparisonReport[]> {
  return apiFetch(`/api/v1/reports?limit=${limit}`, z.array(comparisonReportSchema), { token });
}

export function getComparisonMetrics(
  reportId: string,
  token?: string | null,
): Promise<ModelMetrics[]> {
  return apiFetch(`/api/v1/compare/${reportId}/metrics`, z.array(modelMetricsSchema), {
    token,
  });
}

export function getReport(
  reportId: string,
  token?: string | null,
): Promise<ComparisonReport> {
  return apiFetch(`/api/v1/compare/${reportId}`, comparisonReportSchema, { token });
}
