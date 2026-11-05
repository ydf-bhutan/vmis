import { MyFeedbackDetailPage } from "@/features/feedback/pages/my-feedback-detail-page"

export default async function Page({
  params,
}: {
  params: Promise<{ submissionId: string }>
}) {
  const { submissionId } = await params
  return <MyFeedbackDetailPage id={submissionId} />
}
