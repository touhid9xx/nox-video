import { VideoDetail } from "@/components/videos/video-detail";

export default async function VideoDetailPage({ params }: PageProps<"/dashboard/videos/[id]">) {
  const { id } = await params;
  return <VideoDetail videoId={id} />;
}
