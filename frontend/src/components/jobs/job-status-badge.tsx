import {
  CheckCircle2,
  CircleDashed,
  Loader2,
  TriangleAlert,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { JobStatus } from "@/lib/schemas/jobs";

export const JOB_STATUS_UI: Record<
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

export function JobStatusBadge({ status }: { status: JobStatus }) {
  const ui = JOB_STATUS_UI[status];
  const Icon = ui.icon;
  return (
    <Badge variant="outline" className={`gap-1 ${ui.className}`}>
      <Icon className={status === "running" ? "size-3 animate-spin" : "size-3"} />
      {ui.label}
    </Badge>
  );
}
