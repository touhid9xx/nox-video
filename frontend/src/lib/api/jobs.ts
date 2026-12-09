import { apiFetch, API_BASE_URL } from "@/lib/api/client";
import { jobSchema, type Job } from "@/lib/schemas/jobs";

export function getJob(id: string, token?: string | null): Promise<Job> {
  return apiFetch(`/api/v1/jobs/${id}`, jobSchema, { token });
}

export function jobStreamUrl(id: string): string {
  return `${API_BASE_URL}/api/v1/stream/jobs/${id}`;
}
