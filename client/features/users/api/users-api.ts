import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { User } from "@/features/users/types/user"
import type {
  ApiManagedUser,
  ApiManagedUserStatus,
  CreateApiUserInput,
  ManagedUser,
  ManagedUsersParams,
} from "@/features/users/types/managed-user"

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
  const fullName = [user.first_name, user.middle_name, user.last_name]
    .filter((part): part is string => Boolean(part?.trim()))
    .join(" ")

  return {
    id: user.id,
    fullName: fullName || user.username || user.email,
    cid: "",
    email: user.email,
    phone: user.phone ?? "",
    dateOfBirth: "",
    gender: "",
    maritalStatus: "",
    qualification: "",
    country: "",
    volunteerTerm: "",
    organization: "",
    dzongkhag: "",
    gewog: "",
    village: "",
    role: user.roles.map((role) => role.name).join(", ") || "Unassigned",
    status: user.status === "ACTIVE"
      ? "ACTIVE"
      : user.status === "PENDING"
        ? "PENDING"
        : "INACTIVE",
    apiStatus: user.status,
    activationSent: "Not provided by API",
    lastLogin: formatTimestamp(user.last_login_at),
  }
}

export async function getManagedUsers(params: ManagedUsersParams = {}): Promise<ManagedUser[]> {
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

    const response = await authenticatedApiRequest<PaginatedApiResponse<ApiManagedUser>>(
      `/api/v1/users?${search.toString()}`
    )
    users.push(...response.data)
    hasNext = response.meta.has_next
    page += 1
  }
  return users.map(mapApiManagedUser)
}

export async function getManagedUser(userId: string): Promise<ManagedUser> {
  const response = await authenticatedApiRequest<ApiResponse<ApiManagedUser>>(
    `/api/v1/users/${encodeURIComponent(userId)}`
  )
  return mapApiManagedUser(response.data)
}

export async function createManagedUser(payload: CreateApiUserInput): Promise<ManagedUser> {
  const response = await authenticatedApiRequest<ApiResponse<ApiManagedUser>>("/api/v1/users", {
    method: "POST",
    body: JSON.stringify(payload),
  })
  return mapApiManagedUser(response.data)
}

export async function updateManagedUserStatus(userId: string, active: boolean): Promise<ManagedUser> {
  const status: ApiManagedUserStatus = active ? "ACTIVE" : "DEACTIVATED"
  const response = await authenticatedApiRequest<ApiResponse<ApiManagedUser>>(
    `/api/v1/users/${encodeURIComponent(userId)}/status`,
    { method: "PATCH", body: JSON.stringify({ status }) }
  )
  return mapApiManagedUser(response.data)
}

export async function resendManagedUserAccessLink(userId: string): Promise<void> {
  await authenticatedApiRequest<ApiResponse<{ purpose: "INVITATION" | "RECOVERY"; sent_to: string }>>(
    `/api/v1/users/${encodeURIComponent(userId)}/resend-access-link`,
    { method: "POST" }
  )
}

export async function getCurrentUser(): Promise<User> {
  const response = await authenticatedApiRequest<ApiResponse<User>>("/api/v1/auth/me")
  return response.data
}
