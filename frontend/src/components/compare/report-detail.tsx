"use client";

import { ArrowLeft, Quote } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useComparisonMetrics, useReport } from "@/lib/hooks/use-compare";

export function ReportDetail({ reportId }: { reportId: string }) {
  const report = useReport(reportId);
  const metrics = useComparisonMetrics(reportId);

  if (report.isPending) {
    return (
      <div className="mx-auto flex w-full max-w-5xl flex-col gap-4" aria-busy="true">
        <div className="h-9 w-64 animate-pulse rounded-md bg-muted" />
        <div className="h-32 animate-pulse rounded-xl bg-muted" />
        <div className="h-48 animate-pulse rounded-xl bg-muted" />
      </div>
    );
  }

  if (report.isError) {
    return (
      <div className="glass mx-auto flex w-full max-w-xl flex-col items-center gap-3 rounded-xl p-12 text-center">
        <p className="font-medium">Could not load this report</p>
        <p className="text-sm text-muted-foreground">{report.error.message}</p>
        <Button variant="outline" onClick={() => void report.refetch()}>
          Retry
        </Button>
      </div>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-6">
      <div className="flex items-center gap-3">
        <Button asChild variant="ghost" size="icon" aria-label="Back to comparisons">
          <Link href="/dashboard/compare">
            <ArrowLeft className="size-4" />
          </Link>
        </Button>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Comparison report</h1>
          <p className="font-mono text-xs text-muted-foreground">{reportId}</p>
        </div>
        <Badge variant="outline" className="ml-auto">
          {report.data.job_ids.length} jobs
        </Badge>
      </div>

      <Card className="glass">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Quote className="size-4" /> Summary
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div
            data-testid="compare-summary-callout"
            className="rounded-lg border-l-4 border-primary bg-primary/5 p-4 text-sm"
          >
            {report.data.summary_text ?? "No LLM summary yet for this report."}
          </div>
        </CardContent>
      </Card>

      <Card className="glass">
        <CardHeader>
          <CardTitle>Per-model metrics</CardTitle>
        </CardHeader>
        <CardContent>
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
                    {row.latency_seconds != null ? `${row.latency_seconds.toFixed(2)} s` : "–"}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
