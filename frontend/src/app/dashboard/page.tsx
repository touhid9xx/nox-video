"use client";

import { ExternalLink, Film, Layers, Timer, TrendingUp } from "lucide-react";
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

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useComparisonMetrics, useReports } from "@/lib/hooks/use-compare";
import { useKpis } from "@/lib/hooks/use-dashboard";

const GRAFANA_BASE = process.env.NEXT_PUBLIC_GRAFANA_URL ?? "http://localhost:3001";

const TOOLTIP_STYLE = {
  background: "var(--popover)",
  border: "1px solid var(--border)",
  borderRadius: 8,
  color: "var(--popover-foreground)",
};

function KpiCard({
  label,
  value,
  hint,
  testId,
  icon: Icon,
}: {
  label: string;
  value: string | number;
  hint: string;
  testId: string;
  icon: typeof Film;
}) {
  return (
    <Card className="glass" data-testid={testId}>
      <CardHeader className="flex-row items-center justify-between space-y-0">
        <CardDescription>{label}</CardDescription>
        <Icon className="size-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <p className="text-3xl font-semibold">{value}</p>
        <p className="text-xs text-muted-foreground">{hint}</p>
      </CardContent>
    </Card>
  );
}

function ChartSkeleton() {
  return <div className="h-72 animate-pulse rounded-lg bg-muted" />;
}

function EmptyChart({ message }: { message: string }) {
  return (
    <div className="grid h-72 place-items-center rounded-lg border border-dashed border-border/70 text-sm text-muted-foreground">
      {message}
    </div>
  );
}

export default function DashboardPage() {
  const kpis = useKpis();
  const reports = useReports(1);
  const latestReport = reports.data?.[0];
  const metrics = useComparisonMetrics(latestReport?.id);

  const chartData = (metrics.data ?? []).map((row) => ({
    model: row.model_name,
    PSNR: row.psnr ?? 0,
    "SSIM ×100": (row.ssim ?? 0) * 100,
    "VRAM (MB)": row.vram_peak_mb ?? 0,
  }));

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Overview</h1>
          <p className="text-sm text-muted-foreground">
            KPIs refresh every 30 s from GET /dashboard/kpis.
          </p>
        </div>
        <Button asChild variant="outline" size="sm" className="gap-2">
          <a
            data-testid="grafana-link-queue-health"
            href={`${GRAFANA_BASE}/d/queue-health`}
            target="_blank"
            rel="noreferrer"
          >
            <ExternalLink className="size-3" /> Queue health
          </a>
        </Button>
      </div>

      <div data-testid="dashboard-kpis" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          testId="kpi-videos"
          label="Videos"
          value={kpis.data?.videos_total ?? "–"}
          hint="non-deleted"
          icon={Film}
        />
        <KpiCard
          testId="kpi-jobs-completed"
          label="Jobs completed"
          value={kpis.data?.jobs_completed ?? "–"}
          hint="all models"
          icon={Layers}
        />
        <KpiCard
          testId="kpi-avg-latency"
          label="Avg latency"
          value={kpis.data ? `${kpis.data.avg_latency_seconds.toFixed(2)} s` : "–"}
          hint="per completed job"
          icon={Timer}
        />
        <KpiCard
          testId="kpi-avg-psnr"
          label="Avg PSNR"
          value={kpis.data ? kpis.data.avg_psnr.toFixed(2) : "–"}
          hint={
            kpis.data?.top_model_by_psnr ? `top: ${kpis.data.top_model_by_psnr}` : "no runs yet"
          }
          icon={TrendingUp}
        />
      </div>

      {kpis.isError && <p className="text-sm text-destructive">{kpis.error.message}</p>}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="glass">
          <CardHeader className="flex-row items-start justify-between space-y-0">
            <div className="space-y-1">
              <CardTitle>Model quality</CardTitle>
              <CardDescription>PSNR / SSIM×100 from the latest comparison report.</CardDescription>
            </div>
            <Button asChild variant="outline" size="sm" className="gap-2">
              <a
                data-testid="grafana-link-model-comparison"
                href={`${GRAFANA_BASE}/d/model-comparison`}
                target="_blank"
                rel="noreferrer"
              >
                <ExternalLink className="size-3" /> Grafana
              </a>
            </Button>
          </CardHeader>
          <CardContent>
            {reports.isPending || metrics.isPending ? (
              <ChartSkeleton />
            ) : chartData.length === 0 ? (
              <EmptyChart message="No comparison report yet. Run one from the Compare page." />
            ) : (
              <div data-testid="dashboard-chart-jobs" className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                    <XAxis dataKey="model" stroke="var(--muted-foreground)" fontSize={12} />
                    <YAxis stroke="var(--muted-foreground)" fontSize={12} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend />
                    <Bar dataKey="PSNR" fill="var(--chart-1)" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="SSIM ×100" fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="glass">
          <CardHeader className="flex-row items-start justify-between space-y-0">
            <div className="space-y-1">
              <CardTitle>VRAM trend</CardTitle>
              <CardDescription>VRAM peak per model (6 GB ceiling).</CardDescription>
            </div>
            <Button asChild variant="outline" size="sm" className="gap-2">
              <a
                data-testid="grafana-link-gpu-health"
                href={`${GRAFANA_BASE}/d/gpu-health`}
                target="_blank"
                rel="noreferrer"
              >
                <ExternalLink className="size-3" /> Grafana
              </a>
            </Button>
          </CardHeader>
          <CardContent>
            {reports.isPending || metrics.isPending ? (
              <ChartSkeleton />
            ) : chartData.length === 0 ? (
              <EmptyChart message="No VRAM samples yet." />
            ) : (
              <div data-testid="dashboard-chart-vram" className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                    <XAxis dataKey="model" stroke="var(--muted-foreground)" fontSize={12} />
                    <YAxis stroke="var(--muted-foreground)" fontSize={12} unit=" MB" />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend />
                    <Bar dataKey="VRAM (MB)" fill="var(--chart-4)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
