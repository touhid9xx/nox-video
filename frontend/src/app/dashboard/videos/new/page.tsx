"use client";

import { useQueryClient } from "@tanstack/react-query";
import { FileVideo, Loader2, UploadCloud } from "lucide-react";
import Link from "next/link";
import { useCallback, useState } from "react";
import { useDropzone, type FileRejection } from "react-dropzone";
import { toast } from "sonner";

import { JobStatusBadge } from "@/components/jobs/job-status-badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { createJob } from "@/lib/api/jobs";
import { probeVideo, uploadVideo } from "@/lib/api/videos";
import { jobKeys, videoKeys } from "@/lib/api/query-keys";
import { useJobStream } from "@/lib/hooks/use-job-stream";
import type { JobStatus } from "@/lib/schemas/jobs";
import { uploadVideoFormSchema } from "@/lib/schemas/videos";
import { useAuthStore } from "@/lib/stores/auth-store";
import { cn } from "@/lib/utils";

const MODEL_OPTIONS = [
  { value: "real_esrgan", label: "Real-ESRGAN (x4, fast)" },
  { value: "edvr", label: "EDVR (x4, detail)" },
  { value: "swinir", label: "SwinIR (x4, quality)" },
] as const;

type Phase = "idle" | "working" | "tracking" | "failed";

function asJobStatus(value: string | null | undefined): JobStatus {
  if (value === "running" || value === "completed" || value === "failed" || value === "vram_limit") {
    return value;
  }
  return "queued";
}

export default function NewVideoPage() {
  const accessToken = useAuthStore((state) => state.accessToken);
  const queryClient = useQueryClient();

  const [file, setFile] = useState<File | null>(null);
  const [model, setModel] = useState<string>("real_esrgan");
  const [rejection, setRejection] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [videoId, setVideoId] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const stream = useJobStream(jobId ?? "");
  const status = asJobStatus(stream.lastEvent?.status);
  const progress = Math.min(1, Math.max(0, stream.lastEvent?.progress ?? 0));
  const percent = Math.round(progress * 100);

  const onDrop = useCallback((accepted: File[]) => {
    setRejection(null);
    setFile(accepted[0] ?? null);
  }, []);
  const onDropRejected = useCallback((rejections: FileRejection[]) => {
    setRejection(rejections[0]?.errors[0]?.message ?? "File rejected");
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    onDropRejected,
    accept: {
      "video/mp4": [".mp4"],
      "video/x-matroska": [".mkv"],
      "video/quicktime": [".mov"],
    },
    maxFiles: 1,
    maxSize: 500 * 1024 * 1024,
  });

  const busy = phase === "working" || (phase === "tracking" && !stream.done);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = uploadVideoFormSchema.safeParse({ file, model_name: model });
    if (!parsed.success) {
      toast.error(parsed.error.issues[0]?.message ?? "Invalid form");
      return;
    }
    setErrorMessage(null);
    setPhase("working");
    try {
      const uploaded = await uploadVideo(parsed.data.file, accessToken);
      setVideoId(uploaded.id);
      await probeVideo(uploaded.id, accessToken);
      const job = await createJob(
        { video_id: uploaded.id, model_name: parsed.data.model_name, config: {} },
        accessToken,
      );
      setJobId(job.id);
      setPhase("tracking");
      await queryClient.invalidateQueries({ queryKey: videoKeys.all });
      await queryClient.invalidateQueries({ queryKey: jobKeys.listByVideo(uploaded.id) });
      toast.success("Job enqueued - watching progress");
    } catch (error) {
      setPhase("failed");
      setErrorMessage(error instanceof Error ? error.message : "Upload failed");
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Upload video</h1>
        <p className="text-sm text-muted-foreground">
          mp4 / mkv / mov · max 500 MB · max 60 s. The backend validates magic bytes and
          duration after probe.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="glass space-y-6 rounded-xl p-6">
        <div
          {...getRootProps()}
          data-testid="videos-upload-dropzone"
          className={cn(
            "flex cursor-pointer flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border/80 bg-background/40 px-6 py-12 text-center transition-colors hover:border-primary/60",
            isDragActive && "border-primary bg-primary/5",
            busy && "pointer-events-none opacity-60",
          )}
        >
          <input {...getInputProps()} disabled={busy} />
          <UploadCloud className="size-10 text-muted-foreground" />
          {file ? (
            <div className="flex flex-wrap items-center justify-center gap-2 font-medium">
              <FileVideo className="size-4" />
              <span data-testid="videos-upload-file">{file.name}</span>
              <span className="text-sm font-normal text-muted-foreground">
                ({(file.size / 1024 / 1024).toFixed(1)} MB)
              </span>
            </div>
          ) : (
            <>
              <p className="font-medium">Drag &amp; drop a clip here, or click to browse</p>
              <p className="text-sm text-muted-foreground">mp4, mkv or mov · max 500 MB</p>
            </>
          )}
        </div>

        {rejection && (
          <p role="alert" className="text-sm text-destructive">
            {rejection}
          </p>
        )}

        <div className="space-y-2">
          <label htmlFor="model" className="text-sm font-medium">
            Model
          </label>
          <select
            id="model"
            data-testid="videos-upload-model"
            className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
            value={model}
            onChange={(event) => setModel(event.target.value)}
            disabled={busy}
          >
            {MODEL_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <Button
          type="submit"
          className="w-full gap-2"
          data-testid="videos-upload-submit"
          disabled={!file || busy}
        >
          {busy && <Loader2 className="size-4 animate-spin" />}
          Upload &amp; enqueue
        </Button>
      </form>

      {jobId ? (
        <Card className="glass">
          <CardHeader>
            <CardTitle className="flex flex-wrap items-center justify-between gap-2">
              Processing
              <JobStatusBadge status={status} />
            </CardTitle>
            <CardDescription>
              {stream.done
                ? "The job finished - open it for details."
                : "Queued on the GPU worker (serialized, one job at a time)."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={percent}
              aria-label="Job progress"
              data-testid="upload-job-progress"
              className="h-2 w-full overflow-hidden rounded-full bg-muted"
            >
              <div
                className="h-full rounded-full bg-primary transition-[width] duration-300"
                style={{ width: `${percent}%` }}
              />
            </div>
            <p data-testid="upload-job-percent" className="text-sm text-muted-foreground">
              {percent}% · {status}
              {stream.lastEvent?.vram_peak_mb != null
                ? ` · ${stream.lastEvent.vram_peak_mb} MB VRAM`
                : ""}
            </p>
            {stream.done && (
              <div className="flex flex-wrap gap-2">
                <Button asChild size="sm" variant="outline">
                  <Link href={`/dashboard/jobs/${jobId}`}>Open job</Link>
                </Button>
                {videoId && (
                  <Button asChild size="sm" variant="outline">
                    <Link href={`/dashboard/videos/${videoId}`}>Open video</Link>
                  </Button>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      ) : phase === "working" ? (
        <div data-testid="upload-working" className="glass space-y-3 rounded-xl p-6">
          <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
            <div className="h-full w-1/3 animate-pulse rounded-full bg-primary" />
          </div>
          <p className="text-sm text-muted-foreground">Uploading, probing and enqueueing…</p>
        </div>
      ) : null}

      {errorMessage && (
        <p data-testid="upload-error" role="alert" className="text-sm text-destructive">
          {errorMessage}
        </p>
      )}
    </div>
  );
}
