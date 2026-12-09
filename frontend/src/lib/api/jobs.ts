import { z } from "zod";

import { apiFetch, API_BASE_URL } from "@/lib/api/client";
import { jobSchema, type Job } from "@/lib/schemas/jobs";

export type JobCreatePayload = {
  video_id: string;
  model_name: string;
  config: Record<string, unknown>;
};

export function getJob(id: string, token?: string | null): Promise<Job> {
  return apiFetch(`/api/v1/jobs/${id}`, jobSchema, { token });
}

export function listJobsByVideo(videoId: string, token?: string | null): Promise<Job[]> {
  return apiFetch(`/api/v1/jobs?video_id=${videoId}`, z.array(jobSchema), { token });
}

export function createJob(payload: JobCreatePayload, token?: string | null): Promise<Job> {
  return apiFetch("/api/v1/jobs", jobSchema, { method: "POST", body: payload, token });
}

export function jobStreamUrl(id: string): string {
  return `${API_BASE_URL}/api/v1/stream/jobs/${id}`;
}
