import type { Metadata } from "next"

import { Footer } from "@/components/footer"
import { PublicEventDetailsPage } from "@/features/events/pages/public-event-details-page"

export const metadata: Metadata = { title: "Volunteer event | Y-VIA" }

export default async function EventPage({
  params,
}: {
  params: Promise<{ eventId: string }>
}) {
  const { eventId } = await params
  return (
    <>
      <PublicEventDetailsPage eventId={eventId} />
      <Footer />
    </>
  )
}
