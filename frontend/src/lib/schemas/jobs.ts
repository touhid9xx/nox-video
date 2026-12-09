import { z } from "zod";

export const jobStatusSchema = z.enum([
  "queued",
  "running",
  "completed",
  "failed",
  "vram_limit",
]);
export type JobStatus = z.infer<typeof jobStatusSchema>;

export const jobSchema = z.object({
  id: z.string(),
  video_id: z.string(),
  model_name: z.string(),
  config_json: z.record(z.string(), z.unknown()),
  config_hash: z.string(),
  status: jobStatusSchema,
  progress: z.number(),
  enqueued_at: z.string(),
  started_at: z.string().nullable(),
  completed_at: z.string().nullable(),
  output_video_id: z.string().nullable(),
  error_message: z.string().nullable(),
  vram_peak_mb: z.number().nullable(),
  latency_seconds: z.number().nullable(),
  version: z.number(),
});
export type Job = z.infer<typeof jobSchema>;

export const jobStreamEventSchema = z.object({
  event: z.string(),
  job_id: z.string(),
  status: z.string().nullable().optional(),
  progress: z.number().nullable().optional(),
  message: z.string().nullable().optional(),
  vram_peak_mb: z.number().nullable().optional(),
});
export type JobStreamEvent = z.infer<typeof jobStreamEventSchema>;
