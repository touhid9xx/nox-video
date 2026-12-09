"use client";

import { ArrowLeft, Loader2, RefreshCw, Sparkles } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ModelSuggestSheet } from "@/components/assistant/model-suggest-sheet";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ComparePlayer } from "@/components/videos/compare-player";
import { VideoStatusBadge } from "@/components/videos/video-status-badge";
import { videoContentUrl } from "@/lib/api/videos";
import { formatDate, formatDuration, formatSize } from "@/lib/format";
import { useEnqueueJob, useVideoJobs } from "@/lib/hooks/use-jobs";
import { useVideo } from "@/lib/hooks/use-videos";

const MODEL_OPTIONS = ["real_esrgan", "edvr", "swinir"] as const;

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-border/60 bg-background/40 p-3">
      <p className="text-xs uppercase tracking-widest text-muted-foreground">{label}</p>
      <p className="mt-1 text-xl font-semibold">{value}</p>
    </div>
  );
}

function DetailSkeleton() {
  return (
    <div
      data-testid="video-detail-skeleton"
      className="mx-auto flex w-full max-w-6xl flex-col gap-6"
      aria-busy="true"
    >
      <div className="h-9 w-64 animate-pulse rounded-md bg-muted" />
      <div className="aspect-video animate-pulse rounded-xl bg-muted" />
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="h-48 animate-pulse rounded-xl bg-muted" />
        <div className="h-48 animate-pulse rounded-xl bg-muted" />
      </div>
    </div>
  );
}

export function VideoDetail({ videoId }: { videoId: string }) {
  const { data, isPending, isError, error, refetch } = useVideo(videoId);
  const { data: jobs = [] } = useVideoJobs(videoId);
  const latestJob = jobs.length > 0 ? jobs[0] : undefined;
  const { data: enhancedVideo } = useVideo(latestJob?.output_video_id ?? "");
  const [selectedModel, setSelectedModel] = useState<string>("edvr");
  const enqueue = useEnqueueJob(videoId);

  if (isPending) {
    return <DetailSkeleton />;
  }

  if (isError) {
    return (
      <div className="glass mx-auto flex w-full max-w-xl flex-col items-center gap-3 rounded-xl p-12 text-center">
        <p className="font-medium">Could not load this video</p>
        <p className="text-sm text-muted-foreground">{error.message}</p>
        <Button variant="outline" className="gap-2" onClick={() => void refetch()}>
          <RefreshCw className="size-4" /> Retry
        </Button>
      </div>
    );
  }

  if (!data) {
    return null;
  }

  return (
    <div data-testid="video-detail" className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button asChild variant="ghost" size="icon" aria-label="Back to videos">
            <Link href="/dashboard/videos">
              <ArrowLeft className="size-4" />
            </Link>
          </Button>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">{data.filename}</h1>
            <p className="text-sm text-muted-foreground">
              sha256 {data.sha256.slice(0, 12)}… · {data.ext.toUpperCase()}
            </p>
          </div>
        </div>
        <VideoStatusBadge status={data.status} />
      </div>

      <ComparePlayer
        originalSrc={videoContentUrl(data.id)}
        enhancedSrc={enhancedVideo ? videoContentUrl(enhancedVideo.id) : undefined}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="glass" data-testid="compare-metrics-panel">
          <CardHeader>
            <CardTitle>Quality &amp; cost</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <Metric label="PSNR" value="–" />
              <Metric label="SSIM" value="–" />
              <Metric
                label="VRAM peak"
                value={latestJob?.vram_peak_mb != null ? `${latestJob.vram_peak_mb} MB` : "–"}
              />
              <Metric
                label="Latency"
                value={
                  latestJob?.latency_seconds != null
                    ? `${latestJob.latency_seconds.toFixed(2)} s`
                    : "–"
                }
              />
            </div>
            <p className="text-xs text-muted-foreground">
              PSNR/SSIM are computed by the comparison pipeline (BACKEND-B7).
            </p>
          </CardContent>
        </Card>

        <Card className="glass">
          <CardHeader>
            <CardTitle>Jobs</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {jobs.length === 0 ? (
              <p className="text-sm text-muted-foreground">No jobs yet for this video.</p>
            ) : (
              <ul className="space-y-2">
                {jobs.map((job) => (
                  <li key={job.id}>
                    <Link
                      href={`/dashboard/jobs/${job.id}`}
                      className="flex items-center justify-between gap-3 rounded-lg border border-border/60 px-3 py-2 text-sm transition-colors hover:bg-accent"
                    >
                      <span className="font-medium">{job.model_name}</span>
                      <Badge variant="outline">{job.status}</Badge>
                      <span className="text-xs text-muted-foreground">
                        {Math.round(job.progress * 100)}%
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}

            <div
              data-testid="compare-run-another"
              className="flex flex-wrap items-center gap-2 pt-2"
            >
              <select
                value={selectedModel}
                onChange={(event) => setSelectedModel(event.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
                aria-label="Model for another run"
                data-testid="compare-model-select"
              >
                {MODEL_OPTIONS.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
              <Button
                className="gap-2"
                onClick={() => enqueue.mutate(selectedModel)}
                disabled={enqueue.isPending}
              >
                {enqueue.isPending ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : (
                  <Sparkles className="size-4" />
                )}
                Run another model
              </Button>
              <ModelSuggestSheet
                videoId={videoId}
                onUse={(suggestion) => setSelectedModel(suggestion.model)}
              />
            </div>
          </CardContent>
        </Card>
      </div>

      <Card className="glass">
        <CardHeader>
          <CardTitle>Metadata</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex justify-between gap-4">
            <span className="text-muted-foreground">Resolution</span>
            <span>
              {data.width}×{data.height}
            </span>
          </div>
          <div className="flex justify-between gap-4">
            <span className="text-muted-foreground">Duration</span>
            <span>{formatDuration(data.duration_seconds)}</span>
          </div>
          <div className="flex justify-between gap-4">
            <span className="text-muted-foreground">FPS</span>
            <span>{data.fps.toFixed(1)}</span>
          </div>
          <div className="flex justify-between gap-4">
            <span className="text-muted-foreground">Codec</span>
            <span>{data.codec || "—"}</span>
          </div>
          <div className="flex justify-between gap-4">
            <span className="text-muted-foreground">Size</span>
            <span>{formatSize(data.size_bytes)}</span>
          </div>
          <div className="flex justify-between gap-4">
            <span className="text-muted-foreground">Uploaded</span>
            <span>{formatDate(data.created_at)}</span>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
