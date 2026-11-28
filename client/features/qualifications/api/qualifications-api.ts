import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import { listQuery } from "@/features/management/lib/workflow"

export type Qualification = {
  id: string
  name: string
  description: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}
export type QualificationInput = Pick<Qualification, "name" | "description">
export const deleteQualification = (id: string) =>
  authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/admin/qualifications/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  )
export const getQualification = async (id: string, signal?: AbortSignal) =>
  (
    await authenticatedApiRequest<ApiResponse<Qualification>>(
      `/api/v1/admin/qualifications/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
export const getQualifications = (
  params: {
    page: number
    page_size: number
    search?: string
    is_active?: boolean
    sort_order?: "asc" | "desc"
  },
  signal?: AbortSignal
) =>
  authenticatedApiRequest<PaginatedApiResponse<Qualification>>(
    `/api/v1/admin/qualifications${listQuery(params)}`,
    { signal }
  )

export const searchPublicQualifications = (
  search: string,
  page: number,
  signal?: AbortSignal
) => {
  const query = new URLSearchParams({
    search,
    page: String(page),
    page_size: "20",
  })
  return apiRequest<PaginatedApiResponse<Pick<Qualification, "id" | "name">>>(
    `/api/v1/public/qualifications?${query}`,
    { signal }
  )
}
export const saveQualification = async ({
  id,
  input,
}: {
  id?: string
  input: QualificationInput
}) =>
  (
    await authenticatedApiRequest<ApiResponse<Qualification>>(
      `/api/v1/admin/qualifications${id ? `/${encodeURIComponent(id)}` : ""}`,
      { method: id ? "PATCH" : "POST", body: JSON.stringify(input) }
    )
  ).data
export const setQualificationActive = async ({
  id,
  active,
}: {
  id: string
  active: boolean
}) =>
  (
    await authenticatedApiRequest<ApiResponse<Qualification>>(
      `/api/v1/admin/qualifications/${encodeURIComponent(id)}/status`,
      { method: "PATCH", body: JSON.stringify({ is_active: active }) }
    )
  ).data
