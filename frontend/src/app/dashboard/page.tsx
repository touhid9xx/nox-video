import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const KPI_PLACEHOLDERS = ["Videos", "Jobs completed", "Avg latency", "Avg PSNR"] as const;

export default function DashboardPage() {
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Overview</h1>
          <p className="text-sm text-muted-foreground">
            Live KPIs arrive in BACKEND-B9 / FRONTEND-F9. This is the F2 shell.
          </p>
        </div>
        <Badge variant="secondary">F2 shell</Badge>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {KPI_PLACEHOLDERS.map((label) => (
          <Card key={label} className="glass">
            <CardHeader>
              <CardDescription>{label}</CardDescription>
              <CardTitle className="text-3xl">–</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">No data yet</CardContent>
          </Card>
        ))}
      </div>

      <Card className="glass">
        <CardHeader>
          <CardTitle>No jobs yet</CardTitle>
          <CardDescription>
            Upload a clip in a later stage to start a super-resolution job.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button disabled className="gap-2">
            Upload video
            <Badge variant="outline">soon</Badge>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
