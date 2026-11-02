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
    cid: user.cid ?? "",
    email: user.email,
    phone: user.phone ?? "",
    dateOfBirth: user.date_of_birth?.slice(0, 10) ?? "",
    gender: formatEnumLabel(user.gender),
    maritalStatus: formatEnumLabel(user.marital_status),
    qualification: user.qualification ?? "",
    country: user.country ?? "",
    volunteerTerm: user.volunteer_term ?? "",
    organization: user.organization ?? "",
    dzongkhag: user.dzongkhag ?? "",
    gewog: user.gewog ?? "",
    chiwog: user.chiwog ?? "",
    role: user.roles.map((role) => role.name).join(", ") || "Unassigned",
    reasonForJoining: user.motivation ?? "",
    status:
      user.status === "ACTIVE"
        ? "ACTIVE"
        : user.status === "PENDING"
          ? "PENDING"
          : "INACTIVE",
    apiStatus: user.status,
    roleCodes: user.roles.map((role) => role.code),
    permissions: user.permissions ?? [],
    activationSent: "Not provided by API",
    lastLogin: formatTimestamp(user.last_login_at),
  }
}

function formatEnumLabel(value: string | null): string {
  return (
    value
      ?.toLowerCase()
      .split("_")
      .map((part) => (part ? part[0].toUpperCase() + part.slice(1) : ""))
      .join(" ") ?? ""
  )
}

function apiEnumValue(value: string): string {
  return value.trim().toUpperCase().replace(/[ -]+/g, "_")
}

export async function getManagedUsers(
  params: ManagedUsersParams = {}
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
    >(`/api/v1/users?${search.toString()}`)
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

export function toApiUserInput(
  input: Omit<UpdateApiUserInput, "gender" | "marital_status"> & {
    gender: string
    marital_status: string
  }
): UpdateApiUserInput {
  return {
    ...input,
    gender: apiEnumValue(input.gender),
    marital_status: apiEnumValue(input.marital_status),
  }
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

export async function getCurrentUser(): Promise<User> {
  const response =
    await authenticatedApiRequest<ApiResponse<User>>("/api/v1/auth/me")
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
