import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { Permission } from "@/features/permissions/types/permission"
import type { Role, RolesResponse } from "@/features/permissions/types/role"

const CATALOG_PAGE_SIZE = 100

export async function getRoles(): Promise<Role[]> {
  const roles: Role[] = []
  let page = 1
  let hasNext = true
  while (hasNext) {
    const response = await authenticatedApiRequest<RolesResponse>(
      `/api/v1/roles?page=${page}&page_size=${CATALOG_PAGE_SIZE}`
    )
    roles.push(...response.data)
    hasNext = response.meta.has_next
    page += 1
  }
  return roles
}

export async function getPermissionCatalog(): Promise<Permission[]> {
  const permissions: Permission[] = []
  let page = 1
  let hasNext = true
  while (hasNext) {
    const response = await authenticatedApiRequest<
      PaginatedApiResponse<Permission>
    >(`/api/v1/permissions?page=${page}&page_size=${CATALOG_PAGE_SIZE}`)
    permissions.push(...response.data)
    hasNext = response.meta.has_next
    page += 1
  }
  return permissions
}

export type RoleWritePayload = {
  name: string
  description: string | null
  permission_ids: string[]
}

export type RoleCreatePayload = RoleWritePayload & { code: string }

export async function getRole(roleId: string): Promise<Role> {
  const response = await authenticatedApiRequest<ApiResponse<Role>>(
    `/api/v1/roles/${encodeURIComponent(roleId)}`
  )
  return response.data
}

export async function createRole(payload: RoleCreatePayload): Promise<Role> {
  const response = await authenticatedApiRequest<ApiResponse<Role>>(
    "/api/v1/roles",
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  )
  return response.data
}

export async function updateRole(
  roleId: string,
  payload: RoleWritePayload
): Promise<Role> {
  const response = await authenticatedApiRequest<ApiResponse<Role>>(
    `/api/v1/roles/${encodeURIComponent(roleId)}`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
    }
  )
  return response.data
}

export async function updateRolePermissions(
  roleId: string,
  permissionIds: string[]
): Promise<Role> {
  const response = await authenticatedApiRequest<ApiResponse<Role>>(
    `/api/v1/roles/${encodeURIComponent(roleId)}/permissions`,
    { method: "PUT", body: JSON.stringify({ permission_ids: permissionIds }) }
  )
  return response.data
}

export async function updateRoleStatus(
  roleId: string,
  isActive: boolean
): Promise<Role> {
  const response = await authenticatedApiRequest<ApiResponse<Role>>(
    `/api/v1/roles/${encodeURIComponent(roleId)}/status`,
    { method: "PATCH", body: JSON.stringify({ is_active: isActive }) }
  )
  return response.data
}

export async function deleteRole(roleId: string): Promise<void> {
  await authenticatedApiRequest<ApiResponse<null>>(
    `/api/v1/roles/${encodeURIComponent(roleId)}`,
    { method: "DELETE" }
  )
}
