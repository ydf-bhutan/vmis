import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type {
  ApiResponse,
  PaginatedApiResponse,
  PaginationParams,
} from "@/lib/api/types"
import type { Membership, MembershipSummary } from "../types/membership"
import type { MembershipReviewDetail } from "../types/membership-review"
import { listQuery } from "@/features/management/lib/workflow"
const base = "/api/v1/coordinator/organization-memberships"
export async function getMembershipReview(id: string, signal?: AbortSignal) {
  return (
    await request<ApiResponse<MembershipReviewDetail>>(
      `${base}/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}
export const getMemberships = (
  filters: PaginationParams & {
    status?: string
    organization_id?: string
    search?: string
  },
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<MembershipSummary>>(
    `${base}${listQuery(filters)}`,
    {
      signal,
    }
  )
export const reviewMembership = async ({
  id,
  action,
  comment,
  version,
}: {
  id: string
  action: "approve" | "reject" | "request-revision" | "remove"
  comment?: string
  version: number
}) =>
  (
    await request<ApiResponse<Membership>>(
      `${base}/${encodeURIComponent(id)}/${action}`,
      {
        method: "POST",
        body: JSON.stringify({ version, ...(comment ? { comment } : {}) }),
      }
    )
  ).data
