import type { Permission } from "../types/permission"

export type PermissionGroup = {
  module: string
  title: string
  permissions: {
    code: Permission["code"]
    label: string
    description?: string
  }[]
}

export function getPermissionGroups(catalog: Permission[]): PermissionGroup[] {
  const groups = new Map<string, PermissionGroup>()
  for (const permission of catalog) {
    if (!permission.is_active) continue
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
    })
    groups.set(category, group)
  }
  return [...groups.values()]
    .sort((a, b) => a.title.localeCompare(b.title))
    .map((group) => ({
      ...group,
      permissions: group.permissions.sort((a, b) =>
        a.label.localeCompare(b.label)
      ),
    }))
}
