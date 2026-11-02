import { EventParticipantDetailPage } from "@/features/events/pages/event-participant-detail-page"

export default async function Page({
  params,
}: {
  params: Promise<{ eventId: string; registrationId: string }>
}) {
  const { eventId, registrationId } = await params
  return (
    <EventParticipantDetailPage
      eventId={eventId}
      registrationId={registrationId}
    />
  )
}
