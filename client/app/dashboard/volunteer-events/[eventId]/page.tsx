import { VolunteerEventDetailsPage } from "@/features/events/pages/volunteer-event-details-page"

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ eventId: string }>
  searchParams: Promise<{
    a?: string | string[]
    attendance?: string | string[]
  }>
}) {
  const { eventId } = await params
  const { a, attendance } = await searchParams
  return (
    <VolunteerEventDetailsPage
      eventId={eventId}
      attendanceToken={
        typeof a === "string"
          ? a
          : typeof attendance === "string"
            ? attendance
            : undefined
      }
    />
  )
}
