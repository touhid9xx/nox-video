import { ReportDetail } from "@/components/compare/report-detail";

export default async function CompareReportPage({ params }: PageProps<"/dashboard/compare/[id]">) {
  const { id } = await params;
  return <ReportDetail reportId={id} />;
}
