import { EventDetailsPage } from "@/features/events/pages/event-details-page"

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ eventId: string }>
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>
}) {
  const [{ eventId }, query] = await Promise.all([params, searchParams])
  return (
    <EventDetailsPage
      eventId={eventId}
      initialTab={query.tab === "report" ? "report" : "details"}
    />
  )
}
