"use client";

import { useQuery } from "@tanstack/react-query";

import { getKpis } from "@/lib/api/dashboard";
import { dashboardKeys } from "@/lib/api/query-keys";
import { useAuthStore } from "@/lib/stores/auth-store";

const POLL_INTERVAL_MS = 30_000;

export function useKpis() {
  const accessToken = useAuthStore((state) => state.accessToken);
  return useQuery({
    queryKey: dashboardKeys.kpis(),
    queryFn: () => getKpis(accessToken),
    refetchInterval: POLL_INTERVAL_MS,
  });
}
