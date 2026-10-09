import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { ApiError } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  GnhPillar,
  GnhPillarInput,
} from "@/features/gnh-pillars/types/gnh-pillar"
type ApiRecord = {
  id: string
  name: string
  description: string | null
  pillar_no?: number
  created_at: string
  updated_at: string
}
function mapRecord(record: ApiRecord, index = 0): GnhPillar {
  return {
    id: record.id,
    name: record.name,
    description: record.description ?? "",
    descriptionHtml: "",
    number: record.pillar_no ?? index + 1,
  }
}
export async function getRecords(): Promise<GnhPillar[]> {
  const records: GnhPillar[] = []
  let page = 1
  while (true) {
    const response = await authenticatedApiRequest<
      PaginatedApiResponse<ApiRecord>
    >(`/api/v1/gnh-pillars?page=${page}&page_size=100`)
    const offset = records.length
    records.push(
      ...response.data.map((record, index) => mapRecord(record, offset + index))
    )
    if (!response.meta.has_next) break
    if (!response.data.length || response.meta.page !== page)
      throw new Error("Invalid pagination response")
    page++
  }
  return records
}
export async function getRecord(id: string): Promise<GnhPillar | null> {
  if (
    !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)
  )
    return null
  try {
    const response = await authenticatedApiRequest<ApiResponse<ApiRecord>>(
      `/api/v1/gnh-pillars/${encodeURIComponent(id)}`
    )
    return mapRecord(response.data)
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}
export async function saveRecord(
  input: GnhPillarInput,
  id?: string
): Promise<GnhPillar> {
  const response = await authenticatedApiRequest<ApiResponse<ApiRecord>>(
    `/api/v1/gnh-pillars${id ? "/" + encodeURIComponent(id) : ""}`,
    {
      method: id ? "PATCH" : "POST",
      body: JSON.stringify({
        name: input.name.trim(),
        description: input.description.trim() || null,
      }),
    }
  )
  return mapRecord(response.data)
}
export async function deleteRecord(id: string): Promise<void> {
  await authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/gnh-pillars/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
}
