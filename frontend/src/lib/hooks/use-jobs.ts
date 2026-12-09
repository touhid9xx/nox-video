"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { createJob, listJobsByVideo } from "@/lib/api/jobs";
import { jobKeys } from "@/lib/api/query-keys";
import { useAuthStore } from "@/lib/stores/auth-store";

export function useVideoJobs(videoId: string) {
  const accessToken = useAuthStore((state) => state.accessToken);
  return useQuery({
    queryKey: jobKeys.listByVideo(videoId),
    queryFn: () => listJobsByVideo(videoId, accessToken),
    enabled: Boolean(videoId),
  });
}

export function useEnqueueJob(videoId: string) {
  const accessToken = useAuthStore((state) => state.accessToken);
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (modelName: string) =>
      createJob({ video_id: videoId, model_name: modelName, config: {} }, accessToken),
    onSuccess: (job) => {
      toast.success(`Job queued: ${job.model_name}`);
      void queryClient.invalidateQueries({ queryKey: jobKeys.listByVideo(videoId) });
    },
    onError: (error) => toast.error(error.message),
  });
}
