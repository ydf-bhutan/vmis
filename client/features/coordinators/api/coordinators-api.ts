import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type {
  ApiResponse,
  PaginatedApiResponse,
  PaginationParams,
} from "@/lib/api/types"
import type {
  Coordinator,
  CoordinatorDetail,
  CoordinatorApplication,
  Assignment,
  ApplicationFilters,
  CoordinatorFilters,
} from "../types/coordinator"
import { listQuery } from "@/features/management/lib/workflow"
const base = "/api/v1/admin"
export const getApplications = (
  filters: ApplicationFilters,
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<CoordinatorApplication>>(
    `${base}/coordinator-applications${listQuery(filters)}`,
    { signal }
  )
export const getApplication = async (id: string, signal?: AbortSignal) =>
  (
    await request<ApiResponse<CoordinatorApplication>>(
      `${base}/coordinator-applications/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
export const reviewApplication = async ({
  id,
  action,
  comment,
}: {
  id: string
  action: "approve" | "request-revision" | "reject"
  comment?: string
}) =>
  (
    await request<ApiResponse<CoordinatorApplication>>(
      `${base}/coordinator-applications/${encodeURIComponent(id)}/${action}`,
      { method: "POST", body: JSON.stringify({ comment }) }
    )
  ).data
export const getCoordinators = (
  filters: CoordinatorFilters,
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<Coordinator>>(
    `${base}/coordinators${listQuery(filters)}`,
    { signal }
  )
export const getCoordinator = async (id: string, signal?: AbortSignal) =>
  (
    await request<ApiResponse<CoordinatorDetail>>(
      `${base}/coordinators/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
export const getOrganizationAssignments = (
  id: string,
  filters: PaginationParams,
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<Assignment>>(
    `${base}/organizations/${encodeURIComponent(id)}/coordinators${listQuery(filters)}`,
    { signal }
  )
export const endAssignment = async ({
  id,
  area,
}: {
  id: string
  area: boolean
}) =>
  (
    await request<ApiResponse<Assignment>>(
      `${base}/${area ? "administrative-area" : "organization"}-coordinator-assignments/${encodeURIComponent(id)}/deactivate`,
      { method: "POST" }
    )
  ).data
export const assignCoordinator = async ({
  userId,
  targetId,
  area,
}: {
  userId: string
  targetId: string
  area: boolean
}) =>
  (
    await request<ApiResponse<Assignment>>(
      `${base}/${area ? "administrative-areas" : "organizations"}/${encodeURIComponent(targetId)}/coordinators/${encodeURIComponent(userId)}/assign`,
      { method: "POST" }
    )
  ).data

export const replaceAssignment = async ({
  id,
  area,
  userId,
}: {
  id: string
  area: boolean
  userId: string
}) =>
  (
    await request<ApiResponse<Assignment>>(
      `${base}/${area ? "administrative-area" : "organization"}-coordinator-assignments/${encodeURIComponent(id)}/replace`,
      { method: "POST", body: JSON.stringify({ user_id: userId }) }
    )
  ).data
