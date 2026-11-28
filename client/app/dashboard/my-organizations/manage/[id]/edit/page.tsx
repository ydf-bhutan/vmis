import { ManagedOrganizationPage } from "@/features/organization-memberships/pages/managed-organization-page"

export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  const { id } = await params
  return <ManagedOrganizationPage id={id} edit />
}
