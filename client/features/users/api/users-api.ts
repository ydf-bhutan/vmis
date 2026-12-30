import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { User } from "@/features/users/types/user"
import type {
  ApiManagedUser,
  CreateApiUserInput,
  ManagedUser,
  ManagedUsersParams,
  UpdateApiUserInput,
} from "@/features/users/types/managed-user"

export type PersonOption = {
  id: string
  name: string
  avatar_file_id: string | null
}

/** Names the page asking. The server decides who that page may list. */
export type PeoplePurpose =
  | "audit-logs"
  | "coordinator-applications"
  | "appoint-coordinator"
  | "event-coordinators"

export function getPeopleOptions(
  purpose: PeoplePurpose,
  search: string,
  page: number,
  signal?: AbortSignal,
  eventId?: string
) {
  const params = new URLSearchParams({
    for: purpose,
    search: search.trim(),
    page: String(page),
    page_size: "20",
  })
  if (eventId) params.set("event_id", eventId)
  return authenticatedApiRequest<PaginatedApiResponse<PersonOption>>(
    `/api/v1/lookups/users?${params}`,
    { signal }
  )
}

function formatTimestamp(value: string | null): string {
  if (!value) return "Never"
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? "Unavailable"
    : date.toLocaleString(undefined, {
        month: "short",
        day: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
}

export function mapApiManagedUser(user: ApiManagedUser): ManagedUser {
  return {
    id: user.id,
    fullName: user.full_name || user.email,
    avatarFileId: user.avatar_file_id,
    firstName: user.first_name ?? "",
    lastName: user.last_name ?? "",
    username: user.username,
    email: user.email,
    role: user.roles.map((role) => role.name).join(", ") || "Unassigned",
    status:
      user.status === "ACTIVE"
        ? "ACTIVE"
        : user.status === "PENDING"
          ? "PENDING"
          : "INACTIVE",
    apiStatus: user.status,
    roleCodes: user.roles.map((role) => role.code),
    roles: user.roles.map(({ code, name }) => ({ code, name })),
    canViewVolunteerProfile: user.can_view_volunteer_profile ?? false,
    canViewCoordinatorProfile: user.can_view_coordinator_profile ?? false,
    canManageProfile: user.can_manage_profile ?? false,
    createdAt: user.created_at,
    emailVerifiedAt: user.email_verified_at,
    activationSent: "Not provided by API",
    lastLogin: formatTimestamp(user.last_login_at),
  }
}

export async function getManagedUsers(
  params: ManagedUsersParams = {},
  signal?: AbortSignal
): Promise<ManagedUser[]> {
  const pageSize = Math.min(params.pageSize ?? 100, 100)
  const users: ApiManagedUser[] = []
  let page = params.page ?? 1
  let hasNext = true
  while (hasNext) {
    const search = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
      sort_by: "created_at",
      sort_order: "desc",
    })
    if (params.search?.trim()) search.set("search", params.search.trim())
    if (params.status) search.set("status", params.status)
    if (params.roleId) search.set("role_id", params.roleId)

    const response = await authenticatedApiRequest<
      PaginatedApiResponse<ApiManagedUser>
    >(`/api/v1/users?${search.toString()}`, { signal })
    users.push(...response.data)
    hasNext = response.meta.has_next
    page += 1
  }
  return users.map(mapApiManagedUser)
}

export async function getManagedUser(
  userId: string,
  signal?: AbortSignal
): Promise<ManagedUser> {
  const response = await authenticatedApiRequest<ApiResponse<ApiManagedUser>>(
    `/api/v1/users/${encodeURIComponent(userId)}`,
    { signal }
  )
  return mapApiManagedUser(response.data)
}

export async function createManagedUser(
  payload: CreateApiUserInput
): Promise<ManagedUser> {
  const response = await authenticatedApiRequest<ApiResponse<ApiManagedUser>>(
    "/api/v1/users",
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  )
  return mapApiManagedUser(response.data)
}

export async function updateManagedUser(
  userId: string,
  payload: UpdateApiUserInput
): Promise<ManagedUser> {
  const response = await authenticatedApiRequest<ApiResponse<ApiManagedUser>>(
    `/api/v1/users/${encodeURIComponent(userId)}`,
    { method: "PUT", body: JSON.stringify(payload) }
  )
  return mapApiManagedUser(response.data)
}

export async function updateManagedUserStatus(
  userId: string,
  active: boolean
): Promise<ManagedUser> {
  const response = await authenticatedApiRequest<ApiResponse<ApiManagedUser>>(
    `/api/v1/users/${encodeURIComponent(userId)}/${active ? "activate" : "deactivate"}`,
    { method: "POST" }
  )
  return mapApiManagedUser(response.data)
}

export async function getAssignableRoles() {
  const response = await authenticatedApiRequest<
    ApiResponse<{ id: string; name: string; is_active: boolean }[]>
  >("/api/v1/lookups/roles")
  return response.data
}

export async function resendManagedUserAccessLink(
  userId: string,
  status: "PENDING" | "ACTIVE" | "SUSPENDED"
): Promise<{ purpose: "INVITATION" | "RECOVERY"; sent_to: string }> {
  const action = status === "PENDING" ? "resend-invitation" : "recovery-link"
  const response = await authenticatedApiRequest<
    ApiResponse<{ purpose: "INVITATION" | "RECOVERY"; sent_to: string }>
  >(`/api/v1/users/${encodeURIComponent(userId)}/${action}`, {
    method: "POST",
  })
  return response.data
}

export async function getCurrentUser(signal?: AbortSignal): Promise<User> {
  const response = await authenticatedApiRequest<ApiResponse<User>>(
    "/api/v1/auth/me",
    { signal }
  )
  return response.data
}

export async function deleteManagedUser(
  userId: string,
  input: { confirmation_email: string; reason: string }
): Promise<void> {
  await authenticatedApiRequest(`/api/v1/users/${encodeURIComponent(userId)}`, {
    method: "DELETE",
    body: JSON.stringify(input),
  })
}
