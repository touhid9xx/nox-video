import { Badge } from "@/components/ui/badge";
import type { VideoStatus } from "@/lib/schemas/videos";

const VARIANTS: Record<VideoStatus, { label: string; className: string }> = {
  uploaded: { label: "Uploaded", className: "border-info/40 bg-info/10 text-info" },
  probed: { label: "Probed", className: "border-success/40 bg-success/10 text-success" },
  deleted: { label: "Deleted", className: "border-rose/40 bg-rose/10 text-rose" },
};

export function VideoStatusBadge({ status }: { status: VideoStatus }) {
  const variant = VARIANTS[status];
  return (
    <Badge variant="outline" className={variant.className}>
      {variant.label}
    </Badge>
  );
}
