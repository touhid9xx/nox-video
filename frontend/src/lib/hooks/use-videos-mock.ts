import { useMemo, useState } from "react";

import type { Video, VideoStatusFilter } from "@/lib/schemas/videos";

const MOCK_VIDEOS: Video[] = [
  {
    id: "9f1d1f0a-1000-4000-8000-000000000001",
    filename: "drone-coast-360p.mp4",
    sha256: "a".repeat(64),
    size_bytes: 18_400_000,
    duration_seconds: 12.4,
    width: 640,
    height: 360,
    fps: 30,
    codec: "h264",
    ext: "mp4",
    status: "probed",
    created_at: "2026-12-08T10:15:00Z",
    updated_at: "2026-12-08T10:16:00Z",
  },
  {
    id: "9f1d1f0a-1000-4000-8000-000000000002",
    filename: "interview-closeup.mov",
    sha256: "b".repeat(64),
    size_bytes: 42_100_000,
    duration_seconds: 28.0,
    width: 720,
    height: 480,
    fps: 24,
    codec: "prores",
    ext: "mov",
    status: "probed",
    created_at: "2026-12-08T11:02:00Z",
    updated_at: "2026-12-08T11:03:00Z",
  },
  {
    id: "9f1d1f0a-1000-4000-8000-000000000003",
    filename: "city-night-240p.mp4",
    sha256: "c".repeat(64),
    size_bytes: 9_800_000,
    duration_seconds: 8.2,
    width: 426,
    height: 240,
    fps: 25,
    codec: "h264",
    ext: "mp4",
    status: "uploaded",
    created_at: "2026-12-08T12:20:00Z",
    updated_at: "2026-12-08T12:20:00Z",
  },
  {
    id: "9f1d1f0a-1000-4000-8000-000000000004",
    filename: "skate-trick-480p.mkv",
    sha256: "d".repeat(64),
    size_bytes: 55_600_000,
    duration_seconds: 41.7,
    width: 854,
    height: 480,
    fps: 60,
    codec: "vp9",
    ext: "mkv",
    status: "probed",
    created_at: "2026-12-08T13:45:00Z",
    updated_at: "2026-12-08T13:46:00Z",
  },
  {
    id: "9f1d1f0a-1000-4000-8000-000000000005",
    filename: "product-spin-360p.mp4",
    sha256: "e".repeat(64),
    size_bytes: 12_300_000,
    duration_seconds: 6.8,
    width: 640,
    height: 360,
    fps: 30,
    codec: "h264",
    ext: "mp4",
    status: "uploaded",
    created_at: "2026-12-08T14:10:00Z",
    updated_at: "2026-12-08T14:10:00Z",
  },
  {
    id: "9f1d1f0a-1000-4000-8000-000000000006",
    filename: "old-logo-144p.mp4",
    sha256: "f".repeat(64),
    size_bytes: 2_100_000,
    duration_seconds: 3.5,
    width: 256,
    height: 144,
    fps: 15,
    codec: "h264",
    ext: "mp4",
    status: "probed",
    created_at: "2026-12-07T09:00:00Z",
    updated_at: "2026-12-07T09:01:00Z",
  },
  {
    id: "9f1d1f0a-1000-4000-8000-000000000007",
    filename: "test-pattern.mp4",
    sha256: "1".repeat(64),
    size_bytes: 1_400_000,
    duration_seconds: 5.0,
    width: 320,
    height: 240,
    fps: 30,
    codec: "h264",
    ext: "mp4",
    status: "uploaded",
    created_at: "2026-12-07T15:30:00Z",
    updated_at: "2026-12-07T15:30:00Z",
  },
  {
    id: "9f1d1f0a-1000-4000-8000-000000000008",
    filename: "promo-teaser-360p.mp4",
    sha256: "2".repeat(64),
    size_bytes: 7_700_000,
    duration_seconds: 19.3,
    width: 640,
    height: 360,
    fps: 30,
    codec: "h264",
    ext: "mp4",
    status: "uploaded",
    created_at: "2026-12-06T08:20:00Z",
    updated_at: "2026-12-06T08:21:00Z",
  },
];

const PAGE_SIZE = 5;

export function useVideosMock() {
  const [status, setStatusFilter] = useState<VideoStatusFilter>("all");
  const [page, setPage] = useState(0);

  const filtered = useMemo(
    () => (status === "all" ? MOCK_VIDEOS : MOCK_VIDEOS.filter((v) => v.status === status)),
    [status],
  );
  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, pageCount - 1);
  const items = filtered.slice(currentPage * PAGE_SIZE, currentPage * PAGE_SIZE + PAGE_SIZE);

  return {
    items,
    total: filtered.length,
    status,
    setStatus: (next: VideoStatusFilter) => {
      setStatusFilter(next);
      setPage(0);
    },
    page: currentPage,
    pageCount,
    setPage,
    pageSize: PAGE_SIZE,
  };
}
