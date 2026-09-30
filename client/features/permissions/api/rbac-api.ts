import { ApiError, apiRequest } from "@/lib/api/http"
import type { PaginatedApiResponse } from "@/lib/api/types"
import {
  clearAccessToken,
  getAccessToken,
} from "@/features/auth/lib/access-token"
import { refreshAccessToken } from "@/features/auth/api/auth-api"
import type { Permission } from "@/features/permissions/types/permission"
import type { Role, RolesResponse } from "@/features/permissions/types/role"

const CATALOG_PAGE_SIZE = 100

async function authenticatedGet<T>(path: string): Promise<T> {
  let accessToken = getAccessToken()
  if (!accessToken) accessToken = await refreshAccessToken()

  try {
    return await apiRequest<T>(path, {
      headers: { Authorization: `Bearer ${accessToken}` },
    })
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error
    clearAccessToken()
    accessToken = await refreshAccessToken()
    try {
      return await apiRequest<T>(path, {
        headers: { Authorization: `Bearer ${accessToken}` },
      })
    } catch (retryError) {
      if (retryError instanceof ApiError && retryError.status === 401) {
        clearAccessToken()
      }
      throw retryError
    }
  }
}

export async function getRoles(): Promise<Role[]> {
  const response = await authenticatedGet<RolesResponse>(
    `/api/v1/roles?page=1&page_size=${CATALOG_PAGE_SIZE}`
  )
  return response.data
}

export async function getPermissionCatalog(): Promise<Permission[]> {
  const response = await authenticatedGet<PaginatedApiResponse<Permission>>(
    `/api/v1/permissions?page=1&page_size=${CATALOG_PAGE_SIZE}`
  )
  return response.data
}
