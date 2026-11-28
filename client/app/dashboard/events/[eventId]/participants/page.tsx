import { EventParticipantsPage } from "@/features/events/pages/event-participants-page"

export default async function Page({
  params,
}: {
  params: Promise<{ eventId: string }>
}) {
  const { eventId } = await params
  return <EventParticipantsPage eventId={eventId} />
}
