import type { Appearance } from "@/features/appearance/lib/appearance"
import type { PermissionCode } from "@/features/permissions/types/permission"

export type UserStatus = "PENDING" | "ACTIVE" | "SUSPENDED" | "DEACTIVATED"

export type User = {
  id: string
  email: string
  username: string
  first_name?: string | null
  last_name?: string | null
  full_name?: string | null
  avatar_file_id?: string | null
  appearance?: Appearance | null
  status: UserStatus
  permissions: PermissionCode[]
  role_codes?: string[]
  /** False for administrators while Event settings keeps them from earning. */
  earns_service_hours?: boolean | null
  /** Answered for administrators only: whether they have a membership or request. */
  has_own_organizations?: boolean | null
}
