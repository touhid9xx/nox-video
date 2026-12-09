"use client";

import { useQuery } from "@tanstack/react-query";

import { getComparisonMetrics, getReport, listReports } from "@/lib/api/compare";
import { reportKeys } from "@/lib/api/query-keys";
import { useAuthStore } from "@/lib/stores/auth-store";

export function useReports(limit = 20) {
  const accessToken = useAuthStore((state) => state.accessToken);
  return useQuery({
    queryKey: reportKeys.list(),
    queryFn: () => listReports(limit, accessToken),
  });
}

export function useComparisonMetrics(reportId: string | undefined) {
  const accessToken = useAuthStore((state) => state.accessToken);
  return useQuery({
    queryKey: reportKeys.metrics(reportId ?? "none"),
    queryFn: () => getComparisonMetrics(reportId ?? "", accessToken),
    enabled: Boolean(reportId),
  });
}

export function useReport(reportId: string) {
  const accessToken = useAuthStore((state) => state.accessToken);
  return useQuery({
    queryKey: reportKeys.byId(reportId),
    queryFn: () => getReport(reportId, accessToken),
    enabled: Boolean(reportId),
  });
}
