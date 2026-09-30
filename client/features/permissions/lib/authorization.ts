import type {
  PermissionCode,
  PermissionMatchMode,
} from "@/features/permissions/types/permission"

export function hasPermissions(
  grantedPermissions: ReadonlySet<PermissionCode>,
  requiredPermissions: PermissionCode | readonly PermissionCode[],
  mode: PermissionMatchMode = "all"
): boolean {
  const required = Array.isArray(requiredPermissions)
    ? requiredPermissions
    : [requiredPermissions]

  return mode === "any"
    ? required.some((permission) => grantedPermissions.has(permission))
    : required.every((permission) => grantedPermissions.has(permission))
}
