import type { PaginatedApiResponse } from "@/lib/api/types"
import type { PermissionCode } from "@/features/permissions/types/permission"

export type Role = {
  id: string
  code: string
  name: string
  description: string | null
  is_system_role: boolean
  is_active: boolean
  assigned_user_count?: number
  permissions: PermissionCode[]
  /** Granted permissions that this role cannot lose. */
  required_permissions?: PermissionCode[]
}

export type RolesResponse = PaginatedApiResponse<Role>
