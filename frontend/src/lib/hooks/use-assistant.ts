"use client";

import { useMutation } from "@tanstack/react-query";

import { suggestModel } from "@/lib/api/assistant";
import { useAuthStore } from "@/lib/stores/auth-store";

export function useSuggestModel() {
  const accessToken = useAuthStore((state) => state.accessToken);
  return useMutation({
    mutationFn: (videoId: string) => suggestModel(videoId, accessToken),
  });
}
