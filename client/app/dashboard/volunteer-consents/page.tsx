import { VolunteerConsentsPage } from "@/features/volunteer-consents/pages/volunteer-consents-page"
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ volunteer_search?: string | string[] }>
}) {
  const { volunteer_search } = await searchParams
  return (
    <VolunteerConsentsPage
      initialSearch={
        typeof volunteer_search === "string"
          ? volunteer_search.slice(0, 150)
          : ""
      }
    />
  )
}
