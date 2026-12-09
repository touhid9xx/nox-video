import { JobProgress } from "@/components/jobs/job-progress";

export default async function JobProgressPage({ params }: PageProps<"/dashboard/jobs/[id]">) {
  const { id } = await params;
  return <JobProgress jobId={id} />;
}
