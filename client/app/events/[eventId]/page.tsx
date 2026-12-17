import type { Metadata } from "next"
import { notFound } from "next/navigation"
import { cache } from "react"

import { Footer } from "@/components/footer"
import { getPublicEvent } from "@/features/events/api/public-events-api"
import { publicEventPath } from "@/features/events/lib/event-share"
import {
  eventSocialDetails,
  eventSocialImagePath,
  eventSocialImageSize,
} from "@/features/events/lib/event-social-metadata"
import { PublicEventDetailsPage } from "@/features/events/pages/public-event-details-page"
import { detailDescription, publicMetadata } from "@/lib/seo/metadata"
import { loadPublicDetail } from "@/lib/seo/public-page-data"

type EventPageProps = { params: Promise<{ eventId: string }> }

const loadEvent = cache((id: string) => loadPublicDetail(id, getPublicEvent))

export async function generateMetadata({
  params,
}: EventPageProps): Promise<Metadata> {
  const { eventId } = await params
  const event = await loadEvent(eventId)
  if (!event) {
    return { title: "Volunteer event | Y-VIA", robots: { index: false } }
  }
  return publicMetadata(
    publicEventPath(event.id),
    `${event.title} | Y-VIA`,
    detailDescription(
      [eventSocialDetails(event), event.description]
        .filter(Boolean)
        .join(" · "),
      "View event and registration details on VMIS."
    ),
    {
      url: eventSocialImagePath(event.id),
      ...eventSocialImageSize,
      alt: `Event banner for ${event.title}`,
    }
  )
}

export default async function EventPage({ params }: EventPageProps) {
  const { eventId } = await params
  const event = await loadEvent(eventId)
  if (event === null) notFound()

  return (
    <>
      <PublicEventDetailsPage eventId={eventId} initialEvent={event} />
      <Footer />
    </>
  )
}
