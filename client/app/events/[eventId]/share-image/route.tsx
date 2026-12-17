import { getPublicEvent } from "@/features/events/api/public-events-api"
import { renderEventSocialImage } from "@/features/events/lib/event-social-image"
import { loadPublicDetail } from "@/lib/seo/public-page-data"

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ eventId: string }> }
) {
  const { eventId } = await params
  const event = await loadPublicDetail(eventId, getPublicEvent)
  if (!event) {
    return new Response(null, {
      status: event === null ? 404 : 503,
      headers: { "Cache-Control": "no-store" },
    })
  }
  return renderEventSocialImage(event)
}
