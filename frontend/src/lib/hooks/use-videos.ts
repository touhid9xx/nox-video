"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { videoKeys, type VideoListFilters } from "@/lib/api/query-keys";
import { getVideo, listVideos } from "@/lib/api/videos";
import { useAuthStore } from "@/lib/stores/auth-store";

export function useVideos(filters: VideoListFilters = {}) {
  const accessToken = useAuthStore((state) => state.accessToken);
  return useQuery({
    queryKey: videoKeys.list(filters),
    queryFn: () => listVideos(filters, accessToken),
    placeholderData: keepPreviousData,
  });
}

export function useVideo(id: string) {
  const accessToken = useAuthStore((state) => state.accessToken);
  return useQuery({
    queryKey: videoKeys.byId(id),
    queryFn: () => getVideo(id, accessToken),
    enabled: Boolean(id),
  });
}
