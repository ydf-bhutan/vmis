import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { Organization, OrganizationFilters } from "../types/organization"
import type { OrganizationInput } from "../schemas/organization-schema"
import { listQuery } from "@/features/management/lib/workflow"
import { apiRequest } from "@/lib/api/http"
const base = "/api/v1/admin/organizations"
type OrganizationOption = Pick<Organization, "id" | "name" | "logo_file_id">

export const getManagedOrganizationOptions = (
  search: string,
  page: number,
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<OrganizationOption>>(
    `${base}/options${listQuery({ search, page, page_size: 20 })}`,
    { signal }
  )

export const getPublicOrganizationOptions = (
  search: string,
  page: number,
  signal?: AbortSignal
) =>
  apiRequest<PaginatedApiResponse<OrganizationOption>>(
    `/api/v1/organizations/options${listQuery({ search, page, page_size: 20 })}`,
    { signal }
  )

export const getOrganizations = (
  filters: OrganizationFilters,
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<Organization>>(`${base}${listQuery(filters)}`, {
    signal,
  })
export const getOrganization = async (id: string, signal?: AbortSignal) =>
  (
    await request<ApiResponse<Organization>>(
      `${base}/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
export const getPublicOrganization = async (id: string, signal?: AbortSignal) =>
  (
    await apiRequest<ApiResponse<Pick<Organization, "id" | "name">>>(
      `/api/v1/organizations/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
export const saveOrganization = async ({
  id,
  input,
}: {
  id?: string
  input: OrganizationInput
}) =>
  (
    await request<ApiResponse<Organization>>(
      id ? `${base}/${encodeURIComponent(id)}` : base,
      { method: id ? "PATCH" : "POST", body: JSON.stringify(input) }
    )
  ).data
export const changeOrganizationStatus = async ({
  id,
  action,
}: {
  id: string
  action: "activate" | "suspend"
}) =>
  (
    await request<ApiResponse<Organization>>(
      `${base}/${encodeURIComponent(id)}/${action}`,
      { method: "POST" }
    )
  ).data
export const deleteOrganization = async (id: string) => {
  await request<ApiResponse<null>>(`${base}/${encodeURIComponent(id)}`, {
    method: "DELETE",
  })
}
