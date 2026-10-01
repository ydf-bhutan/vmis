import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { Permission } from "@/features/permissions/types/permission"
import type { Role, RolesResponse } from "@/features/permissions/types/role"

const CATALOG_PAGE_SIZE = 100

export async function getRoles(): Promise<Role[]> {
  const response = await authenticatedApiRequest<RolesResponse>(
    `/api/v1/roles?page=1&page_size=${CATALOG_PAGE_SIZE}`
  )
  return response.data
}

export async function getPermissionCatalog(): Promise<Permission[]> {
  const response = await authenticatedApiRequest<PaginatedApiResponse<Permission>>(
    `/api/v1/permissions?page=1&page_size=${CATALOG_PAGE_SIZE}`
  )
  return response.data
}

export type RoleWritePayload = {
  name: string
  description: string | null
  permission_ids: string[]
}

export type RoleCreatePayload = RoleWritePayload & { code: string }

export async function getRole(roleId: string): Promise<Role> {
  const response = await authenticatedApiRequest<ApiResponse<Role>>(`/api/v1/roles/${encodeURIComponent(roleId)}`)
  return response.data
}

export async function createRole(payload: RoleCreatePayload): Promise<Role> {
  const response = await authenticatedApiRequest<ApiResponse<Role>>("/api/v1/roles", {
    method: "POST",
    body: JSON.stringify(payload),
  })
  return response.data
}

export async function updateRole(roleId: string, payload: RoleWritePayload): Promise<Role> {
  const response = await authenticatedApiRequest<ApiResponse<Role>>(`/api/v1/roles/${encodeURIComponent(roleId)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  })
  return response.data
}
