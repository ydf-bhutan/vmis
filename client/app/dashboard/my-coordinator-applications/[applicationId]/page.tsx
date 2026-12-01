import { notFound } from "next/navigation"
import { MyCoordinatorApplicationDetailsPage } from "@/features/registration/pages/my-coordinator-application-details-page"

export default async function Page({
  params,
}: {
  params: Promise<{ applicationId: string }>
}) {
  const { applicationId } = await params
  if (!/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(applicationId))
    notFound()
  return <MyCoordinatorApplicationDetailsPage applicationId={applicationId} />
}
