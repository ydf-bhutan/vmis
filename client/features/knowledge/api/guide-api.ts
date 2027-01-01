import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  Guide,
  GuideFilters,
  GuideInput,
  GuideSummary,
} from "../types/guide"

const guides = "/api/v1/knowledge/guides"
const guidePath = (id: string) => `${guides}/${encodeURIComponent(id)}`

export function listGuides(filters: GuideFilters, signal?: AbortSignal) {
  const params = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
  })
  if (filters.search) params.set("search", filters.search)
  if (filters.group !== "ALL") params.set("group", filters.group)
  if (filters.state !== "ALL") params.set("state", filters.state)
  return request<PaginatedApiResponse<GuideSummary>>(`${guides}?${params}`, {
    signal,
  })
}

export async function getGuide(id: string, signal?: AbortSignal) {
  return (await request<ApiResponse<Guide>>(guidePath(id), { signal })).data
}

export async function updateGuide(id: string, input: GuideInput) {
  return (
    await request<ApiResponse<Guide>>(guidePath(id), {
      method: "PUT",
      body: JSON.stringify(input),
    })
  ).data
}

/** Puts back the text that comes with VMIS. */
export async function restoreGuide(id: string, revision: number) {
  return (
    await request<ApiResponse<Guide>>(`${guidePath(id)}/restore`, {
      method: "POST",
      body: JSON.stringify({ revision }),
    })
  ).data
}
