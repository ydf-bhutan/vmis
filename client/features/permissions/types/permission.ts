import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"

export const permissionCodes = [
  "users.read",
  "users.create",
  "users.update",
  "users.deactivate",
  "roles.read",
  "roles.create",
  "roles.update",
  "roles.delete",
  "roles.assign",
  "permissions.read",
  "activities.read",
  "activities.create",
  "activities.update",
  "activities.delete",
  "registrations.read",
  "registrations.create",
  "registrations.cancel",
  "checkins.read",
  "checkins.record",
  "hours.read",
  "hours.verify",
  "reports.read",
  "settings.read",
  "settings.update",
  "profile.read",
  "profile.update",
] as const

export type PermissionCode = (typeof permissionCodes)[number]

export type Permission = {
  id: string
  code: PermissionCode
  name: string
  description: string | null
  created_at: string
}

export type PermissionResponse = ApiResponse<Permission>
export type PermissionsResponse = PaginatedApiResponse<Permission>

export type Role = {
  id: string
  code: string
  name: string
  description: string | null
  is_system_role: boolean
  is_active: boolean
  permissions: PermissionCode[]
}

export type RoleResponse = ApiResponse<Role>
export type RolesResponse = PaginatedApiResponse<Role>

export type PermissionMatchMode = "all" | "any"
