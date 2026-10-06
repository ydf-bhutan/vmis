import type { Permission } from "@/features/permissions/types/permission"
import { permissionDefinitions } from "@/features/permissions/data/permission-catalog"

export function getPermissionGroups(catalog: Permission[]) {
  const catalogByCode = new Map(catalog.map((permission) => [permission.code, permission]))
  const groups = new Map<string, { title: string; permissions: { code: Permission["code"]; label: string }[] }>()
  const knownCodes = new Set<Permission["code"]>()

  for (const definition of permissionDefinitions) {
    const permission = catalogByCode.get(definition.code)
    if (!permission) continue

    const group = groups.get(definition.group) ?? {
      title: definition.group,
      permissions: [],
    }
    group.permissions.push({ code: permission.code, label: definition.label })
    groups.set(definition.group, group)
    knownCodes.add(permission.code)
  }

  const unknownPermissions = catalog.filter((permission) => !knownCodes.has(permission.code))
  if (unknownPermissions.length) {
    groups.set("Other Permissions", {
      title: "Other Permissions",
      permissions: unknownPermissions.map((permission) => ({
        code: permission.code,
        label: permission.name,
      })),
    })
  }

  return [...groups.values()]
}
