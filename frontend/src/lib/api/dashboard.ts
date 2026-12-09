import { apiFetch } from "@/lib/api/client";
import { kpiSnapshotSchema, type KpiSnapshot } from "@/lib/schemas/dashboard";

export function getKpis(token?: string | null): Promise<KpiSnapshot> {
  return apiFetch("/api/v1/dashboard/kpis", kpiSnapshotSchema, { token });
}
