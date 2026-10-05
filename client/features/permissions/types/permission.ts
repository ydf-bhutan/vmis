import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { PermissionCode } from "@/features/permissions/data/permission-catalog"

export type { PermissionCode } from "@/features/permissions/data/permission-catalog"

export type Permission = {
  id: string
  code: PermissionCode
  name: string
  description: string | null
  created_at: string
}

export type PermissionResponse = ApiResponse<Permission>
export type PermissionsResponse = PaginatedApiResponse<Permission>

export type PermissionMatchMode = "all" | "any"
