import type {
  PermissionCode,
  PermissionMatchMode,
} from "@/features/permissions/types/permission"

export function hasPermissions(
  grantedPermissions: readonly string[] | ReadonlySet<string>,
  requiredPermissions: PermissionCode | readonly PermissionCode[],
  mode: PermissionMatchMode = "all"
): boolean {
  const required = Array.isArray(requiredPermissions)
    ? requiredPermissions
    : [requiredPermissions]
  const granted =
    grantedPermissions instanceof Set
      ? grantedPermissions
      : new Set(grantedPermissions)

  if (required.length === 0) {
    return false
  }

  return mode === "any"
    ? required.some((permission) => granted.has(permission))
    : required.every((permission) => granted.has(permission))
}
