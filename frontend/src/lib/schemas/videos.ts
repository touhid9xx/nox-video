import { z } from "zod";

export const videoStatusSchema = z.enum(["uploaded", "probed", "deleted"]);
export type VideoStatus = z.infer<typeof videoStatusSchema>;

export const videoSchema = z.object({
  id: z.string(),
  filename: z.string(),
  sha256: z.string(),
  size_bytes: z.number().int().nonnegative(),
  duration_seconds: z.number().nonnegative(),
  width: z.number().int(),
  height: z.number().int(),
  fps: z.number(),
  codec: z.string(),
  ext: z.string(),
  status: videoStatusSchema,
  created_at: z.string(),
  updated_at: z.string(),
});
export type Video = z.infer<typeof videoSchema>;

export const videoListResponseSchema = z.object({
  items: z.array(videoSchema),
  total: z.number().int(),
  limit: z.number().int(),
  offset: z.number().int(),
});
export type VideoListResponse = z.infer<typeof videoListResponseSchema>;

export const videoStatusFilterSchema = z.enum(["all", "uploaded", "probed", "deleted"]);
export type VideoStatusFilter = z.infer<typeof videoStatusFilterSchema>;

export const uploadVideoFormSchema = z.object({
  model_name: z.enum(["real_esrgan", "edvr", "swinir"]),
  file: z.custom<File>(
    (value) => typeof File !== "undefined" && value instanceof File,
    { message: "Choose a video file" },
  ),
});
export type UploadVideoForm = z.infer<typeof uploadVideoFormSchema>;
