import { OwnOrganizationRequestPage } from "@/features/organization-memberships/pages/own-organization-request-page"

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>
  searchParams: Promise<{ application?: string }>
}) {
  const [{ id }, { application }] = await Promise.all([params, searchParams])
  return (
    <OwnOrganizationRequestPage
      id={id}
      application={
        application === "cluster" || application === "dzongkhag"
          ? application
          : undefined
      }
    />
  )
}
