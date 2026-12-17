import { UserDetailsPage } from "@/features/users/pages/user-details-page"

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ edit?: string }>
}) {
  return <UserDetailsPage startEditing={(await searchParams).edit === "true"} />
}
