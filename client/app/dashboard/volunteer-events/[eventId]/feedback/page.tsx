import { VolunteerEventFeedbackPage } from "@/features/events/pages/volunteer-event-feedback-page"

export default async function Page({
  params,
}: {
  params: Promise<{ eventId: string }>
}) {
  const { eventId } = await params
  return <VolunteerEventFeedbackPage key={eventId} eventId={eventId} />
}
