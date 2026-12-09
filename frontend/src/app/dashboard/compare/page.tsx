"use client";

import { BarChart3, Clapperboard, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useComparisonMetrics, useReports } from "@/lib/hooks/use-compare";
import { useVideos } from "@/lib/hooks/use-videos";
import { formatDate } from "@/lib/format";

// One axis for four metrics: values are unit-scaled (labels say how); the table is exact.
const CHART_BARS = [
  { key: "PSNR", color: "var(--chart-1)" },
  { key: "SSIM ×100", color: "var(--chart-2)" },
  { key: "Latency (s)", color: "var(--chart-3)" },
  { key: "VRAM (100 MB)", color: "var(--chart-4)" },
] as const;

function LoadingCard({ label }: { label: string }) {
  return (
    <div className="space-y-2">
      <div className="h-6 w-40 animate-pulse rounded bg-muted" />
      <div className="h-40 animate-pulse rounded-lg bg-muted" />
      <span className="sr-only">{label}</span>
    </div>
  );
}

function ErrorCard({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="flex flex-col items-center gap-3 py-8 text-center">
      <p className="font-medium">Could not load comparison data</p>
      <p className="text-sm text-muted-foreground">{message}</p>
      <Button variant="outline" className="gap-2" onClick={onRetry}>
        <RefreshCw className="size-4" /> Retry
      </Button>
    </div>
  );
}

export default function ComparePage() {
  const [selectedVideoId, setSelectedVideoId] = useState("");

  const videos = useVideos({ limit: 50 });
  const reports = useReports();
  // Default to the newest report's source video: outputs are often selected by mistake
  // (they appear first in the video list) and reports are keyed by the SOURCE video.
  const effectiveVideoId = selectedVideoId || reports.data?.[0]?.source_video_id || "";
  const latestReport = useMemo(
    () => reports.data?.find((report) => report.source_video_id === effectiveVideoId),
    [reports.data, effectiveVideoId],
  );
  const metrics = useComparisonMetrics(latestReport?.id);

  const videoName = (id: string) =>
    videos.data?.items.find((video) => video.id === id)?.filename ?? `${id.slice(0, 8)}…`;

  const chartData = (metrics.data ?? []).map((row) => ({
    model: row.model_name,
    PSNR: row.psnr ?? 0,
    "SSIM ×100": (row.ssim ?? 0) * 100,
    "Latency (s)": row.latency_seconds ?? 0,
    "VRAM (100 MB)": (row.vram_peak_mb ?? 0) / 100,
  }));

  return (
    <div data-testid="compare-page" className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Compare models</h1>
        <p className="text-sm text-muted-foreground">
          Pick a source video to see its latest comparison: quality (PSNR/SSIM) vs cost
          (latency/VRAM).
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor="compare-video" className="text-sm text-muted-foreground">
          Source video
        </label>
        <select
          id="compare-video"
          data-testid="compare-video-select"
          className="h-9 max-w-full rounded-md border border-input bg-background px-3 text-sm"
          value={effectiveVideoId}
          onChange={(event) => setSelectedVideoId(event.target.value)}
        >
          <option value="">Select a video…</option>
          {(videos.data?.items ?? []).map((video) => (
            <option key={video.id} value={video.id}>
              {video.filename}
            </option>
          ))}
        </select>
        {videos.isError && <span className="text-sm text-destructive">{videos.error.message}</span>}
      </div>

      {!effectiveVideoId ? (
        <Card className="glass">
          <CardContent className="flex flex-col items-center gap-2 py-12 text-center text-muted-foreground">
            <Clapperboard className="size-8" />
            <p>Pick a source video to see its latest comparison.</p>
          </CardContent>
        </Card>
      ) : (
        <>
          <Card className="glass">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <BarChart3 className="size-4" /> Model comparison
              </CardTitle>
              <CardDescription>
                Scaled units keep four metrics on one axis; the table below has exact values.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {reports.isPending ? (
                <LoadingCard label="Loading comparison chart" />
              ) : latestReport === undefined ? (
                <p className="py-8 text-center text-sm text-muted-foreground">
                  No comparison report for this video yet. Pick the source video a comparison
                  was run on, or start one from a video page.
                </p>
              ) : metrics.isPending ? (
                <LoadingCard label="Loading comparison chart" />
              ) : metrics.isError ? (
                <ErrorCard message={metrics.error.message} onRetry={() => void metrics.refetch()} />
              ) : chartData.length === 0 ? (
                <p className="py-8 text-center text-sm text-muted-foreground">
                  This report has no per-model metrics yet.
                </p>
              ) : (
                <div data-testid="compare-model-chart" className="h-80 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                      <XAxis dataKey="model" stroke="var(--muted-foreground)" fontSize={12} />
                      <YAxis stroke="var(--muted-foreground)" fontSize={12} />
                      <Tooltip
                        contentStyle={{
                          background: "var(--popover)",
                          border: "1px solid var(--border)",
                          borderRadius: 8,
                          color: "var(--popover-foreground)",
                        }}
                      />
                      <Legend />
                      {CHART_BARS.map((bar) => (
                        <Bar
                          key={bar.key}
                          dataKey={bar.key}
                          fill={bar.color}
                          radius={[4, 4, 0, 0]}
                        />
                      ))}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </CardContent>
          </Card>

          <Card className="glass">
            <CardHeader>
              <CardTitle>Per-model metrics</CardTitle>
            </CardHeader>
            <CardContent>
              {(metrics.data ?? []).length === 0 ? (
                <p className="py-6 text-center text-sm text-muted-foreground">
                  No per-model metrics to show yet.
                </p>
              ) : (
                <Table data-testid="compare-metrics-table">
                  <TableHeader>
                    <TableRow>
                      <TableHead>Model</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>PSNR</TableHead>
                      <TableHead>SSIM</TableHead>
                      <TableHead>VRAM peak</TableHead>
                      <TableHead>Latency</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(metrics.data ?? []).map((row) => (
                      <TableRow key={row.job_id}>
                        <TableCell className="font-medium">{row.model_name}</TableCell>
                        <TableCell>
                          <Badge variant="outline">{row.status}</Badge>
                        </TableCell>
                        <TableCell>{row.psnr != null ? row.psnr.toFixed(2) : "–"}</TableCell>
                        <TableCell>{row.ssim != null ? row.ssim.toFixed(3) : "–"}</TableCell>
                        <TableCell>
                          {row.vram_peak_mb != null ? `${row.vram_peak_mb} MB` : "–"}
                        </TableCell>
                        <TableCell>
                          {row.latency_seconds != null
                            ? `${row.latency_seconds.toFixed(2)} s`
                            : "–"}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </>
      )}

      <Card className="glass">
        <CardHeader>
          <CardTitle>Reports</CardTitle>
          <CardDescription>Recent comparison reports.</CardDescription>
        </CardHeader>
        <CardContent>
          {reports.isPending ? (
            <LoadingCard label="Loading reports" />
          ) : reports.isError ? (
            <ErrorCard message={reports.error.message} onRetry={() => void reports.refetch()} />
          ) : (reports.data ?? []).length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">No reports yet.</p>
          ) : (
            <Table data-testid="reports-table">
              <TableHeader>
                <TableRow>
                  <TableHead>Report</TableHead>
                  <TableHead>Source video</TableHead>
                  <TableHead>Jobs</TableHead>
                  <TableHead>Created</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {(reports.data ?? []).map((report) => (
                  <TableRow key={report.id}>
                    <TableCell className="font-mono text-xs">
                      <Link
                        href={`/dashboard/compare/${report.id}`}
                        className="underline-offset-4 hover:underline"
                      >
                        {report.id.slice(0, 8)}…
                      </Link>
                    </TableCell>
                    <TableCell>{videoName(report.source_video_id)}</TableCell>
                    <TableCell>{report.job_ids.length}</TableCell>
                    <TableCell>{formatDate(report.created_at)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
