"use client";

import { Clapperboard, Plus, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { VideoStatusBadge } from "@/components/videos/video-status-badge";
import { useVideos } from "@/lib/hooks/use-videos";
import { formatDate, formatDuration, formatSize } from "@/lib/format";
import { videoStatusFilterSchema, type VideoStatus } from "@/lib/schemas/videos";

const PAGE_SIZE = 5;

export default function VideosPage() {
  const [status, setStatusFilter] = useState<"all" | VideoStatus>("all");
  const [page, setPage] = useState(0);

  const filters = useMemo(
    () => ({
      status: status === "all" ? undefined : status,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    }),
    [status, page],
  );
  const { data, isPending, isError, error, isFetching, refetch } = useVideos(filters);

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Videos</h1>
          <p className="text-sm text-muted-foreground">
            Live data from GET /api/v1/videos (TanStack Query + Zod).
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
          onChange={(event) => {
            setStatusFilter(videoStatusFilterSchema.parse(event.target.value));
            setPage(0);
          }}
        >
          <option value="all">All</option>
          <option value="uploaded">Uploaded</option>
          <option value="probed">Probed</option>
          <option value="deleted">Deleted</option>
        </select>
        <span className="text-sm text-muted-foreground">
          {total} result(s){isFetching ? " · refreshing…" : ""}
        </span>
      </div>

      {isPending ? (
        <div data-testid="videos-loading" className="glass space-y-3 rounded-xl p-6">
          {Array.from({ length: 4 }, (_, index) => (
            <div key={index} className="h-8 animate-pulse rounded-md bg-muted" />
          ))}
        </div>
      ) : isError ? (
        <div
          data-testid="videos-error"
          className="glass flex flex-col items-center gap-3 rounded-xl p-12 text-center"
        >
          <p className="font-medium">Could not load videos</p>
          <p className="text-sm text-muted-foreground">{error.message}</p>
          <Button variant="outline" className="gap-2" onClick={() => void refetch()}>
            <RefreshCw className="size-4" /> Retry
          </Button>
        </div>
      ) : items.length === 0 ? (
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
                  <TableCell className="font-medium">
                    <Link
                      href={`/dashboard/videos/${video.id}`}
                      className="underline-offset-4 hover:underline"
                    >
                      {video.filename}
                    </Link>
                  </TableCell>
                  <TableCell>
                    <VideoStatusBadge status={video.status} />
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
                    {formatDate(video.created_at)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      <div className="flex items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          Page {page + 1} of {pageCount} · {PAGE_SIZE} per page
        </p>
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            data-testid="videos-prev"
            disabled={page === 0}
            onClick={() => setPage((current) => Math.max(0, current - 1))}
          >
            Prev
          </Button>
          <Button
            variant="outline"
            size="sm"
            data-testid="videos-next"
            disabled={page + 1 >= pageCount}
            onClick={() => setPage((current) => current + 1)}
          >
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}
