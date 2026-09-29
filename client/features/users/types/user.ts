import type { PermissionCode } from "@/features/permissions/types/permission"

export type UserStatus = "PENDING" | "ACTIVE" | "SUSPENDED" | "DEACTIVATED"

export type User = {
  id: string
  email: string
  username: string
  status: UserStatus
  permissions: PermissionCode[]
}
