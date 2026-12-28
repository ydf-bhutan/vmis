import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { PermissionCode } from "@/features/permissions/data/permission-catalog"

export type { PermissionCode } from "@/features/permissions/data/permission-catalog"

export type Permission = {
  id: string
  code: PermissionCode
  name: string
  description: string | null
  category: string
  module: string
  is_active: boolean
  updated_at: string
  created_at: string
  module_name?: string
  risk?: string
  sort_order?: number
  capabilities?: PermissionCapability[]
}

export type PermissionCapability = {
  id: string
  name: string
  description: string
  codes: PermissionCode[]
  risk: string
}

export type PermissionResponse = ApiResponse<Permission>
export type PermissionsResponse = PaginatedApiResponse<Permission>

export type PermissionMatchMode = "all" | "any"
