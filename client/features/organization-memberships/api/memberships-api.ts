import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type {
  ApiResponse,
  PaginatedApiResponse,
  PaginationParams,
} from "@/lib/api/types"
import type { Membership } from "../types/membership"
import { listQuery } from "@/features/management/lib/workflow"
const base = "/api/v1/coordinator/organization-memberships"
export const getMemberships = (
  filters: PaginationParams & { status?: string; organization_id?: string },
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<Membership>>(`${base}${listQuery(filters)}`, {
    signal,
  })
export const reviewMembership = async ({
  id,
  action,
  comment,
}: {
  id: string
  action: "approve" | "reject"
  comment?: string
}) =>
  (
    await request<ApiResponse<Membership>>(
      `${base}/${encodeURIComponent(id)}/${action}`,
      {
        method: "POST",
        ...(action === "reject" ? { body: JSON.stringify({ comment }) } : {}),
      }
    )
  ).data
