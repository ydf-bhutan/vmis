import { AnnouncementDetailPage } from "@/features/announcements/pages/announcement-detail-page"

export default async function Page({
  params,
}: {
  params: Promise<{ announcementId: string }>
}) {
  const { announcementId } = await params
  return <AnnouncementDetailPage announcementId={announcementId} />
}
