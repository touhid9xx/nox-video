"use client";

import { ChevronLeft, ChevronRight, Clapperboard, Plus } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useVideosMock } from "@/lib/hooks/use-videos-mock";
import { videoStatusFilterSchema, type VideoStatus } from "@/lib/schemas/videos";

const STATUS_STYLES: Record<VideoStatus, string> = {
  uploaded: "border-info/40 bg-info/10 text-info",
  probed: "border-success/40 bg-success/10 text-success",
  deleted: "border-rose/40 bg-rose/10 text-rose",
};

function formatDuration(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const rest = Math.round(seconds % 60);
  return `${minutes}:${String(rest).padStart(2, "0")}`;
}

function formatSize(bytes: number): string {
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function VideosPage() {
  const { items, total, status, setStatus, page, pageCount, setPage, pageSize } = useVideosMock();

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Videos</h1>
          <p className="text-sm text-muted-foreground">
            Mock data for F3; wired to the API in F4.
          </p>
        </div>
        <Button asChild className="gap-2">
          <Link href="/dashboard/videos/new">
            <Plus className="size-4" /> Upload video
          </Link>
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor="status-filter" className="text-sm text-muted-foreground">
          Status
        </label>
        <select
          id="status-filter"
          data-testid="videos-status-filter"
          className="h-9 rounded-md border border-input bg-background px-3 text-sm"
          value={status}
          onChange={(event) => setStatus(videoStatusFilterSchema.parse(event.target.value))}
        >
          <option value="all">All</option>
          <option value="uploaded">Uploaded</option>
          <option value="probed">Probed</option>
          <option value="deleted">Deleted</option>
        </select>
        <span className="text-sm text-muted-foreground">{total} result(s)</span>
      </div>

      {items.length === 0 ? (
        <div
          data-testid="videos-empty"
          className="glass flex flex-col items-center gap-3 rounded-xl p-12 text-center"
        >
          <Clapperboard className="size-10 text-muted-foreground" />
          <p className="font-medium">No videos match this filter</p>
          <p className="text-sm text-muted-foreground">Upload a clip or pick another status.</p>
          <Button asChild variant="outline" className="gap-2">
            <Link href="/dashboard/videos/new">
              <Plus className="size-4" /> Upload video
            </Link>
          </Button>
        </div>
      ) : (
        <div className="glass overflow-hidden rounded-xl">
          <Table data-testid="videos-table">
            <TableHeader>
              <TableRow>
                <TableHead>File</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Resolution</TableHead>
                <TableHead>Duration</TableHead>
                <TableHead>Size</TableHead>
                <TableHead>Created</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((video) => (
                <TableRow key={video.id} data-testid="videos-row">
                  <TableCell className="font-medium">{video.filename}</TableCell>
                  <TableCell>
                    <Badge variant="outline" className={STATUS_STYLES[video.status]}>
                      {video.status}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {video.width}×{video.height}
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {formatDuration(video.duration_seconds)}
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {formatSize(video.size_bytes)}
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {video.created_at.slice(0, 10)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      <div className="flex items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          Page {page + 1} of {pageCount} · {pageSize} per page
        </p>
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            className="gap-1"
            data-testid="videos-prev"
            disabled={page === 0}
            onClick={() => setPage(page - 1)}
          >
            <ChevronLeft className="size-4" /> Prev
          </Button>
          <Button
            variant="outline"
            size="sm"
            className="gap-1"
            data-testid="videos-next"
            disabled={page >= pageCount - 1}
            onClick={() => setPage(page + 1)}
          >
            Next <ChevronRight className="size-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}
