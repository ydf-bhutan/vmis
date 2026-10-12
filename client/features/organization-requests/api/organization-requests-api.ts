import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  OrganizationRequest,
  OrganizationRequestFilters,
} from "../types/organization-request"
import { listQuery } from "@/features/management/lib/workflow"
const base = "/api/v1/admin/organization-registration-requests"
export const getOrganizationRequests = (
  filters: OrganizationRequestFilters,
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<OrganizationRequest>>(
    `${base}${listQuery(filters)}`,
    { signal }
  )
export const getOrganizationRequest = async (
  id: string,
  signal?: AbortSignal
) =>
  (
    await request<ApiResponse<OrganizationRequest>>(
      `${base}/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
export const reviewOrganizationRequest = async ({
  id,
  action,
  comment,
  existing_organization_id,
}: {
  id: string
  action: "approve" | "request-revision" | "reject"
  comment?: string
  existing_organization_id?: string
}) =>
  (
    await request<ApiResponse<OrganizationRequest>>(
      `${base}/${encodeURIComponent(id)}/${action}`,
      {
        method: "POST",
        body: JSON.stringify({
          comment,
          ...(action === "approve" ? { existing_organization_id } : {}),
        }),
      }
    )
  ).data
