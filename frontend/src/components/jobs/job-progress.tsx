"use client";

import { useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  CheckCircle2,
  CircleDashed,
  Loader2,
  TriangleAlert,
  XCircle,
} from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { getJob } from "@/lib/api/jobs";
import { jobKeys } from "@/lib/api/query-keys";
import { useJobStream } from "@/lib/hooks/use-job-stream";
import type { JobStatus } from "@/lib/schemas/jobs";
import { useAuthStore } from "@/lib/stores/auth-store";

const STATUS_UI: Record<
  JobStatus,
  { label: string; className: string; icon: typeof Loader2 }
> = {
  queued: {
    label: "Queued",
    className: "border-warning/40 bg-warning/10 text-warning",
    icon: CircleDashed,
  },
  running: {
    label: "Running",
    className: "border-warning/40 bg-warning/10 text-warning",
    icon: Loader2,
  },
  completed: {
    label: "Completed",
    className: "border-success/40 bg-success/10 text-success",
    icon: CheckCircle2,
  },
  failed: {
    label: "Failed",
    className: "border-rose/40 bg-rose/10 text-rose",
    icon: XCircle,
  },
  vram_limit: {
    label: "VRAM limit",
    className: "border-rose/40 bg-rose/10 text-rose",
    icon: TriangleAlert,
  },
};

function asJobStatus(value: string | null | undefined): JobStatus {
  if (value === "running" || value === "completed" || value === "failed" || value === "vram_limit") {
    return value;
  }
  return "queued";
}

const RADIUS = 56;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

export function JobProgress({ jobId }: { jobId: string }) {
  const accessToken = useAuthStore((state) => state.accessToken);
  const { data: job } = useQuery({
    queryKey: jobKeys.byId(jobId),
    queryFn: () => getJob(jobId, accessToken),
  });
  const { connected, done, events, lastEvent } = useJobStream(jobId);

  const status = asJobStatus(lastEvent?.status ?? job?.status);
  const progress = Math.min(1, Math.max(0, lastEvent?.progress ?? job?.progress ?? 0));
  const vramPeak = lastEvent?.vram_peak_mb ?? job?.vram_peak_mb ?? null;
  const statusUi = STATUS_UI[status];
  const StatusIcon = statusUi.icon;
  const dashOffset = CIRCUMFERENCE * (1 - progress);

  return (
    <div data-testid="job-progress" className="mx-auto flex w-full max-w-4xl flex-col gap-6">
      <div className="flex items-center gap-3">
        <Button asChild variant="ghost" size="icon" aria-label="Back to videos">
          <Link href="/dashboard/videos">
            <ArrowLeft className="size-4" />
          </Link>
        </Button>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Job progress</h1>
          <p className="font-mono text-xs text-muted-foreground">{jobId}</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-[auto_1fr]">
        <Card className="glass">
          <CardContent className="flex flex-col items-center gap-4 p-6">
            <div data-testid="job-progress-ring" className="relative size-40">
              <svg viewBox="0 0 128 128" className="size-40 -rotate-90">
                <circle
                  cx="64"
                  cy="64"
                  r={RADIUS}
                  fill="none"
                  strokeWidth="10"
                  className="stroke-muted"
                />
                <circle
                  cx="64"
                  cy="64"
                  r={RADIUS}
                  fill="none"
                  strokeWidth="10"
                  strokeLinecap="round"
                  className="stroke-primary transition-[stroke-dashoffset] duration-500"
                  strokeDasharray={CIRCUMFERENCE}
                  strokeDashoffset={dashOffset}
                />
              </svg>
              <span
                data-testid="job-progress-value"
                className="absolute inset-0 grid place-items-center text-2xl font-semibold"
              >
                {Math.round(progress * 100)}%
              </span>
            </div>

            <Badge
              variant="outline"
              data-testid="job-status-chip"
              className={`gap-1 ${statusUi.className}`}
            >
              <StatusIcon className={status === "running" ? "size-3 animate-spin" : "size-3"} />
              {statusUi.label}
            </Badge>

            <div
              data-testid="job-stream-indicator"
              className="flex items-center gap-2 text-xs text-muted-foreground"
            >
              <span
                className={`size-2 rounded-full ${
                  connected ? "animate-pulse bg-success" : done ? "bg-muted-foreground" : "bg-warning"
                }`}
              />
              {connected ? "Live" : done ? "Stream ended" : "Connecting…"}
            </div>
          </CardContent>
        </Card>

        <Card className="glass">
          <CardHeader>
            <CardTitle>Details</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3 text-sm">
            <span className="text-muted-foreground">Model</span>
            <span>{job?.model_name ?? "–"}</span>
            <span className="text-muted-foreground">Status</span>
            <span>{statusUi.label}</span>
            <span className="text-muted-foreground">VRAM peak</span>
            <span>{vramPeak !== null ? `${vramPeak} MB` : "–"}</span>
            <span className="text-muted-foreground">Latency</span>
            <span>
              {job?.latency_seconds != null ? `${job.latency_seconds.toFixed(3)} s` : "–"}
            </span>
            <span className="text-muted-foreground">Config hash</span>
            <span className="truncate font-mono text-xs">{job?.config_hash ?? "–"}</span>
          </CardContent>
        </Card>
      </div>

      <Card className="glass">
        <CardHeader>
          <CardTitle>Event log</CardTitle>
        </CardHeader>
        <CardContent>
          <ol
            data-testid="job-log-tail"
            className="max-h-64 space-y-1 overflow-y-auto font-mono text-xs"
          >
            {events.length === 0 ? (
              <li className="text-muted-foreground">Waiting for events…</li>
            ) : (
              events.map((event, index) => (
                <li key={`${event.event}-${index}`} className="flex gap-3">
                  <span className="text-muted-foreground">{event.event}</span>
                  <span>{event.status ?? "–"}</span>
                  <span>{event.progress != null ? `${Math.round(event.progress * 100)}%` : "–"}</span>
                </li>
              ))
            )}
          </ol>
        </CardContent>
      </Card>
    </div>
  );
}
