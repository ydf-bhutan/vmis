import { MyOrganizationsPage } from "@/features/organization-memberships/pages/my-organizations-page"

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ application?: string; tab?: string }>
}) {
  const { application, tab } = await searchParams
  return (
    <MyOrganizationsPage
      application={
        application === "cluster" || application === "dzongkhag"
          ? application
          : undefined
      }
      initialTab={tab === "requests" ? "requests" : "memberships"}
    />
  )
}
