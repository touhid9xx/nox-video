import { z } from "zod";

import { apiFetch, apiUpload, API_BASE_URL } from "@/lib/api/client";
import type { VideoListFilters } from "@/lib/api/query-keys";
import {
  videoListResponseSchema,
  videoSchema,
  type Video,
  type VideoListResponse,
} from "@/lib/schemas/videos";

function buildQuery(filters: VideoListFilters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value === undefined || value === "" || value === "all") continue;
    params.set(key, String(value));
  }
  const queryString = params.toString();
  return queryString ? `?${queryString}` : "";
}

export function listVideos(
  filters: VideoListFilters = {},
  token?: string | null,
): Promise<VideoListResponse> {
  return apiFetch(`/api/v1/videos${buildQuery(filters)}`, videoListResponseSchema, { token });
}

export function getVideo(id: string, token?: string | null): Promise<Video> {
  return apiFetch(`/api/v1/videos/${id}`, videoSchema, { token });
}

/** Direct file URL for <video src> (browsers can't send bearer headers there). */
export function videoContentUrl(id: string): string {
  return `${API_BASE_URL}/api/v1/videos/${id}/content`;
}

export function uploadVideo(file: File, token?: string | null): Promise<Video> {
  const formData = new FormData();
  formData.append("file", file);
  return apiUpload("/api/v1/videos/upload", formData, videoSchema, { token });
}

export function probeVideo(id: string, token?: string | null): Promise<Video> {
  return apiFetch(`/api/v1/videos/${id}/probe`, videoSchema, { method: "POST", token });
}

export function deleteVideo(id: string, token?: string | null): Promise<void> {
  return apiFetch(`/api/v1/videos/${id}`, z.void(), { method: "DELETE", token });
}
