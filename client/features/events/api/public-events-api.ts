import { apiRequest } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { EventParticipationFormat } from "./events-api"

export type PublicEventSummary = {
  id: string
  title: string
  event_type_name: string
  start_at: string
  end_at: string
  timezone_name: string
  participation_format: EventParticipationFormat
  registration_closes_at: string
  banner_url?: string | null
  banner_theme?: string | null
}

export type PublicEventDetail = PublicEventSummary & {
  description: string | null
  venue_name: string | null
  min_age: number | null
  max_age: number | null
  registration_open: boolean
}

export async function getPublicEvent(id: string, signal?: AbortSignal) {
  return (
    await apiRequest<ApiResponse<PublicEventDetail>>(
      `/api/v1/public/events/${encodeURIComponent(id)}`,
      { signal, cache: "no-store", credentials: "omit" }
    )
  ).data
}

export function eventBannerUrl(value?: string | null) {
  if (!value) return undefined
  try {
    const url = new URL(value)
    if (
      !url.username &&
      !url.password &&
      (url.protocol === "https:" ||
        (process.env.NODE_ENV === "development" && url.protocol === "http:"))
    )
      return url.href
  } catch {
    return undefined
  }
}

export function listPublicEvents(page: number, signal?: AbortSignal) {
  return apiRequest<PaginatedApiResponse<PublicEventSummary>>(
    `/api/v1/public/events?page=${page}&page_size=3`,
    { signal, cache: "no-store", credentials: "omit" }
  )
}
