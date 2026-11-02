import { ResourceDetailsPage } from "@/features/resources/pages/resource-details-page"

export default async function Page({
  params,
}: {
  params: Promise<{ resourceId: string }>
}) {
  const { resourceId } = await params
  return <ResourceDetailsPage resourceId={resourceId} />
}
