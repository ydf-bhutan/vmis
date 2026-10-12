import { ResourceFormPage } from "@/features/resources/pages/resource-form-page"

export default async function Page({
  params,
}: {
  params: Promise<{ resourceId: string }>
}) {
  const { resourceId } = await params
  return <ResourceFormPage resourceId={resourceId} />
}
