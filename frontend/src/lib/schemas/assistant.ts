import { z } from "zod";

export const modelSuggestionSchema = z.object({
  model: z.enum(["real_esrgan", "edvr", "swinir"]),
  tile: z.number().int(),
  fp16: z.boolean(),
  reason: z.string(),
});
export type ModelSuggestion = z.infer<typeof modelSuggestionSchema>;
