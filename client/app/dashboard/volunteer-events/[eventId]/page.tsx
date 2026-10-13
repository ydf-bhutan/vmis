import { VolunteerEventDetailsPage } from "@/features/events/pages/volunteer-event-details-page"

export default async function Page({
  params,
}: {
  params: Promise<{ eventId: string }>
}) {
  const { eventId } = await params
  return <VolunteerEventDetailsPage eventId={eventId} />
}
