import { VolunteerApplicationsPage } from "@/features/volunteers/pages/volunteer-applications-page"

export default async function Page({
  params,
}: PageProps<"/dashboard/volunteer-applications/[id]">) {
  const { id } = await params
  return <VolunteerApplicationsPage id={id} />
}
