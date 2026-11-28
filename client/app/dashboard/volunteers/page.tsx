import { VolunteersPage } from "@/features/volunteers/pages/volunteers-page"
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{
    organization_id?: string
    organization_name?: string
    tab?: string
  }>
}) {
  const params = await searchParams
  return (
    <VolunteersPage
      organizationId={params.organization_id}
      organizationName={params.organization_name}
      showShortlists={params.tab === "shortlists"}
    />
  )
}
