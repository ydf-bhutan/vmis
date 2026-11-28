import { VolunteerEventDetailsPage } from "@/features/events/pages/volunteer-event-details-page"

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ eventId: string }>
  searchParams: Promise<{ attendance?: string | string[] }>
}) {
  const { eventId } = await params
  const { attendance } = await searchParams
  return (
    <VolunteerEventDetailsPage
      eventId={eventId}
      attendanceToken={typeof attendance === "string" ? attendance : undefined}
    />
  )
}
