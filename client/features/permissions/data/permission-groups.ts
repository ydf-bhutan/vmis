import type { Permission } from "../types/permission"

export type PermissionGroup = {
  module: string
  title: string
  permissions: {
    code: Permission["code"]
    label: string
    description?: string
    sensitive?: boolean
  }[]
}

/** Groups active permissions by category, in the order the API defines. */
export function getPermissionGroups(catalog: Permission[]): PermissionGroup[] {
  const groups = new Map<string, PermissionGroup>()
  const ordered = catalog
    .filter((permission) => permission.is_active)
    .sort(
      (a, b) =>
        (a.sort_order ?? 0) - (b.sort_order ?? 0) ||
        a.name.localeCompare(b.name)
    )
  for (const permission of ordered) {
    const category = permission.category || "Other"
    const group = groups.get(category) ?? {
      module: category,
      title: category,
      permissions: [],
    }
    group.permissions.push({
      code: permission.code,
      label: permission.name,
      description:
        permission.description !== permission.name
          ? (permission.description ?? undefined)
          : undefined,
      sensitive: permission.risk === "sensitive",
    })
    groups.set(category, group)
  }
  return [...groups.values()]
}
