import type { Permission } from "@/features/permissions/types/permission"

export type PermissionGroup = {
  module: string
  title: string
  permissions: { code: Permission["code"]; label: string }[]
}

function moduleTitle(module: string): string {
  switch (module) {
    case "users":
      return "User Management"
    case "roles":
      return "Role Management"
    case "permissions":
      return "Permission Catalog"
    default:
      return module
        .replace(/([a-z\d])([A-Z])/g, "$1 $2")
        .split(/[._\s-]+/)
        .filter(Boolean)
        .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
        .join(" ")
  }
}

export function getPermissionGroups(catalog: Permission[]): PermissionGroup[] {
  const groups = new Map<string, PermissionGroup>()

  for (const permission of catalog) {
    // Older responses without module metadata still group by their code prefix.
    const moduleCode = permission.module?.trim() || permission.code.split(".", 1)[0]
    const group = groups.get(moduleCode) ?? {
      module: moduleCode,
      title: moduleTitle(moduleCode),
      permissions: [],
    }
    group.permissions.push({ code: permission.code, label: permission.name })
    groups.set(moduleCode, group)
  }

  return [...groups.values()]
    .sort(
      (a, b) =>
        a.title.localeCompare(b.title, "en") ||
        a.module.localeCompare(b.module, "en")
    )
    .map((group) => ({
      ...group,
      permissions: group.permissions.sort(
        (a, b) =>
          a.label.localeCompare(b.label, "en") ||
          a.code.localeCompare(b.code, "en")
      ),
    }))
}
