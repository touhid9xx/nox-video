import { z } from "zod";

import { jobStatusSchema } from "@/lib/schemas/jobs";

export const comparisonReportSchema = z.object({
  id: z.string(),
  source_video_id: z.string(),
  job_ids: z.array(z.string()),
  summary_text: z.string().nullable(),
  prompt_version: z.string().nullable(),
  llm_model: z.string().nullable(),
  temperature: z.number().nullable(),
  created_at: z.string(),
});
export type ComparisonReport = z.infer<typeof comparisonReportSchema>;

export const modelMetricsSchema = z.object({
  model_name: z.string(),
  job_id: z.string(),
  status: jobStatusSchema,
  psnr: z.number().nullable(),
  ssim: z.number().nullable(),
  vram_peak_mb: z.number().nullable(),
  latency_seconds: z.number().nullable(),
});
export type ModelMetrics = z.infer<typeof modelMetricsSchema>;
