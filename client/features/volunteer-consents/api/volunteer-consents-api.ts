import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  ConsentFilters,
  ConsentSummary,
  ConsentDetail,
} from "../types/volunteer-consent"
import { listQuery, type ConsentMode } from "@/features/management/lib/workflow"
const base = (mode: ConsentMode) => `/api/v1/${mode}/volunteer-consents`
export const getConsents = (
  mode: ConsentMode,
  filters: ConsentFilters,
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<ConsentSummary>>(
    `${base(mode)}${listQuery(filters)}`,
    { signal }
  )
export const getConsent = async (
  mode: ConsentMode,
  id: string,
  signal?: AbortSignal
) =>
  (
    await request<ApiResponse<ConsentDetail>>(
      `${base(mode)}/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
export const reviewConsent = async ({
  mode,
  id,
  action,
  comment,
  expected_updated_at,
}: {
  mode: ConsentMode
  id: string
  action: "verify" | "request-revision" | "reject"
  comment?: string
  expected_updated_at?: string
}) =>
  (
    await request<ApiResponse<ConsentDetail>>(
      `${base(mode)}/${encodeURIComponent(id)}/${action}`,
      { method: "POST", body: JSON.stringify({ comment, expected_updated_at }) }
    )
  ).data
