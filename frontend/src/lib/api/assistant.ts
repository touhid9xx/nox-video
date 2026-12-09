import { apiFetch } from "@/lib/api/client";
import { modelSuggestionSchema, type ModelSuggestion } from "@/lib/schemas/assistant";

export function suggestModel(
  videoId: string,
  token?: string | null,
): Promise<ModelSuggestion> {
  return apiFetch("/api/v1/assistant/suggest-model", modelSuggestionSchema, {
    method: "POST",
    body: { video_id: videoId },
    token,
  });
}
