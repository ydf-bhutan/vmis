import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { OrganizationRequest } from "@/features/organization-requests/types/organization-request"
import type { Membership } from "../types/membership"

export type OwnMembership = Membership & {
  organization_name: string
  reviewed_at: string | null
  review_comment: string | null
}
export type OwnOrganizationEntry = {
  organization_id: string
  organization_name: string
  logo_file_id?: string | null
  membership: OwnMembership | null
  coordinator: boolean
  can_manage: boolean
}
export function myCoordinatorAreas(page: number, signal?: AbortSignal) {
  return request<PaginatedApiResponse<{ id: string; name: string }>>(
    `/api/v1/me/coordinator-areas?page=${page}&page_size=20`,
    { signal }
  )
}
export function myOrganizations(
  page: number,
  filters: { search?: string; status?: string },
  signal?: AbortSignal
) {
  const params = new URLSearchParams({ page: String(page), page_size: "20" })
  if (filters.search) params.set("search", filters.search)
  if (filters.status) params.set("status", filters.status)
  return request<PaginatedApiResponse<OwnOrganizationEntry>>(
    `/api/v1/me/organizations?${params}`,
    { signal }
  )
}
export type OwnMembershipStatus =
  | "PENDING"
  | "REVISION_REQUIRED"
  | "REJECTED"
  | "ACTIVE"
  | "INACTIVE"
  | "LEFT"
  | "REMOVED"
export type OwnOrganizationRequestStatus =
  "PENDING" | "APPROVED" | "REJECTED" | "REVISION_REQUIRED" | "CANCELLED"
export function myMemberships(
  page: number,
  current: boolean,
  filters: { search?: string; status?: OwnMembershipStatus } = {},
  signal?: AbortSignal
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: "20",
    current: String(current),
  })
  if (filters.search) params.set("search", filters.search)
  if (filters.status) params.set("status", filters.status)
  return request<PaginatedApiResponse<OwnMembership>>(
    `/api/v1/me/organization-memberships?${params}`,
    { signal }
  )
}
export function myOrganizationRequests(
  page: number,
  filters: {
    search?: string
    status?: OwnOrganizationRequestStatus
  } = {},
  signal?: AbortSignal
) {
  const params = new URLSearchParams({ page: String(page), page_size: "20" })
  if (filters.search) params.set("search", filters.search)
  if (filters.status) params.set("status", filters.status)
  return request<PaginatedApiResponse<OrganizationRequest>>(
    `/api/v1/me/organization-registration-requests?${params}`,
    { signal }
  )
}
export async function myOrganizationRequest(id: string, signal?: AbortSignal) {
  return (
    await request<ApiResponse<OrganizationRequest>>(
      `/api/v1/me/organization-registration-requests/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}
export async function membershipAction(
  id: string,
  action: "leave" | "make-primary"
) {
  return (
    await request<ApiResponse<Membership>>(
      `/api/v1/me/organization-memberships/${encodeURIComponent(id)}/${action}`,
      { method: "POST" }
    )
  ).data
}
export async function organizationRequestAction(
  id: string,
  action: "cancel" | "resubmit"
) {
  return (
    await request<ApiResponse<OrganizationRequest>>(
      `/api/v1/me/organization-registration-requests/${encodeURIComponent(id)}/${action}`,
      { method: "POST" }
    )
  ).data
}
export async function editOrganizationRequest(
  id: string,
  input: Record<string, unknown>
) {
  return (
    await request<ApiResponse<OrganizationRequest>>(
      `/api/v1/me/organization-registration-requests/${encodeURIComponent(id)}`,
      { method: "PATCH", body: JSON.stringify(input) }
    )
  ).data
}

/** What reviewers see; people themselves wait for approval. */
export function reviewedMembershipLabel(row: OwnMembership) {
  return row.status === "PENDING" ? "Awaiting review" : membershipLabel(row)
}
export function membershipLabel(row: OwnMembership) {
  if (row.status === "PENDING") return "Awaiting approval"
  if (row.status === "REVISION_REQUIRED") return "Changes requested"
  if (row.status === "REJECTED") return "Rejected"
  if (row.status === "LEFT" && !row.joined_at) return "Withdrawn"
  if (row.status === "REMOVED" && !row.joined_at) return "Not approved"
  return (
    {
      ACTIVE: "Active",
      LEFT: "Left",
      REMOVED: "Removed",
      INACTIVE: "Inactive",
    }[row.status] ?? row.status
  )
}
export function organizationDate(value: string | null | undefined) {
  return value
    ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
        new Date(value)
      )
    : "—"
}
export const organizationOwnerKey = (ownerId: string) =>
  ["my-organizations", ownerId] as const

export async function getOwnMembership(id: string, signal?: AbortSignal) {
  return (
    await request<
      ApiResponse<
        OwnMembership & {
          actions: import("@/features/management/lib/workflow").WorkflowAction[]
        }
      >
    >(`/api/v1/me/organization-memberships/${encodeURIComponent(id)}`, {
      signal,
    })
  ).data
}
export async function resubmitMembership(id: string, version: number) {
  return (
    await request<ApiResponse<OwnMembership>>(
      `/api/v1/me/organization-memberships/${encodeURIComponent(id)}/resubmit`,
      { method: "POST", body: JSON.stringify({ version }) }
    )
  ).data
}
