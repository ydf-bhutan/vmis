import { apiRequest } from "@/lib/api/http"
import type { PaginatedApiResponse } from "@/lib/api/types"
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
}

export function listPublicEvents(page: number, signal?: AbortSignal) {
  return apiRequest<PaginatedApiResponse<PublicEventSummary>>(
    `/api/v1/public/events?page=${page}&page_size=3`,
    { signal, cache: "no-store", credentials: "omit" }
  )
}
