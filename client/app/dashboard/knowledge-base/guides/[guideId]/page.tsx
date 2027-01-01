import { GuidePage } from "@/features/knowledge/pages/guide-page"

export default async function Page({
  params,
}: {
  params: Promise<{ guideId: string }>
}) {
  const { guideId } = await params
  return <GuidePage guideId={decodeURIComponent(guideId)} />
}
