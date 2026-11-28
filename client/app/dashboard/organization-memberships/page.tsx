import { MembershipsPage } from "@/features/organization-memberships/pages/memberships-page"

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{
    organization_id?: string
    organization_name?: string
  }>
}) {
  const params = await searchParams
  return (
    <MembershipsPage
      organizationId={params.organization_id}
      organizationName={params.organization_name}
    />
  )
}
