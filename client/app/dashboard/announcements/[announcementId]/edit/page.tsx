import { AnnouncementEditPage } from "@/features/announcements/pages/announcement-form-page"

export default async function Page({
  params,
}: {
  params: Promise<{ announcementId: string }>
}) {
  const { announcementId } = await params
  return <AnnouncementEditPage announcementId={announcementId} />
}
