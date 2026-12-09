import { z } from "zod";

export const kpiSnapshotSchema = z.object({
  videos_total: z.number().int(),
  jobs_completed: z.number().int(),
  avg_latency_seconds: z.number(),
  avg_psnr: z.number(),
  top_model_by_psnr: z.string().nullable(),
});
export type KpiSnapshot = z.infer<typeof kpiSnapshotSchema>;
