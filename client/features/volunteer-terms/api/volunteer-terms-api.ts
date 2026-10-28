import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type {
  VolunteerTerm,
  VolunteerTermInput,
} from "@/features/volunteer-terms/types/volunteer-term"

export async function getVolunteerTerms(): Promise<VolunteerTerm[]> {
  const terms: VolunteerTerm[] = []
  let page = 1
  let hasNext = true

  while (hasNext) {
    const response = await authenticatedApiRequest<
      PaginatedApiResponse<VolunteerTerm>
    >(
      `/api/v1/volunteer-terms?page=${page}&page_size=100&sort_by=name&sort_order=asc`
    )
    terms.push(...response.data)
    hasNext = response.meta.has_next
    page += 1
  }

  return terms
}

export async function getVolunteerTerm(termId: string): Promise<VolunteerTerm> {
  const response = await authenticatedApiRequest<ApiResponse<VolunteerTerm>>(
    `/api/v1/volunteer-terms/${encodeURIComponent(termId)}`
  )
  return response.data
}

export async function createVolunteerTerm(
  input: VolunteerTermInput
): Promise<VolunteerTerm> {
  const response = await authenticatedApiRequest<ApiResponse<VolunteerTerm>>(
    "/api/v1/volunteer-terms",
    { method: "POST", body: JSON.stringify(input) }
  )
  return response.data
}

export async function updateVolunteerTerm(
  termId: string,
  input: VolunteerTermInput
): Promise<VolunteerTerm> {
  const response = await authenticatedApiRequest<ApiResponse<VolunteerTerm>>(
    `/api/v1/volunteer-terms/${encodeURIComponent(termId)}`,
    { method: "PUT", body: JSON.stringify(input) }
  )
  return response.data
}

export async function updateVolunteerTermStatus(
  termId: string,
  isActive: boolean
): Promise<VolunteerTerm> {
  const response = await authenticatedApiRequest<ApiResponse<VolunteerTerm>>(
    `/api/v1/volunteer-terms/${encodeURIComponent(termId)}/status`,
    { method: "PATCH", body: JSON.stringify({ is_active: isActive }) }
  )
  return response.data
}

export function deleteVolunteerTerm(id: string) {
  return authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/volunteer-terms/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
}
