import { EventFormPage } from "@/features/events/pages/event-form-page"

export default async function Page({
  params,
}: {
  params: Promise<{ eventId: string }>
}) {
  const { eventId } = await params
  return <EventFormPage eventId={eventId} />
}
