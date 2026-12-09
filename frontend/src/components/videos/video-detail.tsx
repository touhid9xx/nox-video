"use client";

import { ArrowLeft, MonitorPlay, RefreshCw } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { VideoStatusBadge } from "@/components/videos/video-status-badge";
import { useVideo } from "@/lib/hooks/use-videos";
import { formatDate, formatDuration, formatSize } from "@/lib/format";

function DetailSkeleton() {
  return (
    <div
      data-testid="video-detail-skeleton"
      className="mx-auto flex w-full max-w-6xl flex-col gap-6"
      aria-busy="true"
    >
      <div className="h-9 w-64 animate-pulse rounded-md bg-muted" />
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <div className="aspect-video animate-pulse rounded-xl bg-muted" />
        <div className="h-64 animate-pulse rounded-xl bg-muted" />
      </div>
    </div>
  );
}

export function VideoDetail({ videoId }: { videoId: string }) {
  const { data, isPending, isError, error, refetch } = useVideo(videoId);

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

      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <Card className="glass overflow-hidden">
          <CardHeader>
            <CardTitle>Source preview</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid aspect-video place-items-center rounded-lg border border-dashed border-border/70 bg-muted/30 text-muted-foreground">
              <div className="flex flex-col items-center gap-2">
                <MonitorPlay className="size-10" />
                <p className="text-sm">Compare player arrives in FRONTEND-F6</p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="glass">
          <CardHeader>
            <CardTitle>Metadata</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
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

      <Card className="glass">
        <CardHeader>
          <CardTitle>Jobs</CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          Job list and live progress arrive in FRONTEND-F5.
        </CardContent>
      </Card>
    </div>
  );
}
