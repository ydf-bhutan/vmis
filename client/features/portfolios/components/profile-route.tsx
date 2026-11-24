import { ProfilePage } from "../pages/profile-page"
import type { ProfileView } from "../lib/profile-paths"

export type ProfileSearchParams = Promise<{
  application?: string | string[]
  flow?: string | string[]
}>
export async function ProfileRoute({
  view = "overview",
  searchParams,
}: {
  view?: ProfileView
  searchParams: ProfileSearchParams
}) {
  const { application, flow } = await searchParams
  return (
    <ProfilePage
      view={view}
      joinVolunteer={view === "complete" && flow === "volunteer"}
      organizationIntent={
        view === "organization" && flow === "request" ? "request" : undefined
      }
      application={
        application === "cluster" || application === "dzongkhag"
          ? application
          : undefined
      }
    />
  )
}
