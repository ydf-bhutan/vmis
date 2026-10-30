import type { Permission, PermissionCapability } from "../types/permission"

export type PermissionGroup = {
  module: string
  title: string
  category?: string
  permissions: {
    code: Permission["code"]
    label: string
    description?: string
    risk?: string
  }[]
  capabilities?: PermissionCapability[]
}

function titleFromModule(module: string) {
  return module
    .split(/[._\s-]+/)
    .filter(Boolean)
    .map((part) => part[0].toUpperCase() + part.slice(1))
    .join(" ")
}

export function getPermissionGroups(catalog: Permission[]): PermissionGroup[] {
  const active = catalog.filter((permission) => permission.is_active !== false)
  const available = new Set(active.map((permission) => permission.code))
  const groups = new Map<string, PermissionGroup>()
  for (const permission of active) {
    const moduleName =
      permission.module?.trim() || permission.code.split(".")[0]
    const group: PermissionGroup = groups.get(moduleName) ?? {
      module: moduleName,
      title: permission.module_name || titleFromModule(moduleName),
      category: permission.category,
      permissions: [],
      capabilities: [],
    }
    group.permissions.push({
      code: permission.code,
      label: permission.name,
      description:
        permission.description ?? `Allow ${permission.name.toLowerCase()}.`,
      risk: permission.risk,
    })
    for (const capability of permission.capabilities ?? []) {
      if (
        capability.codes.every((code) => available.has(code)) &&
        !group.capabilities?.some((item) => item.id === capability.id)
      )
        group.capabilities?.push(capability)
    }
    groups.set(moduleName, group)
  }
  return [...groups.values()]
    .sort(
      (a, b) =>
        (a.category ?? "").localeCompare(b.category ?? "") ||
        a.title.localeCompare(b.title)
    )
    .map((group) => {
      const covered = new Set(group.capabilities?.flatMap((item) => item.codes))
      for (const permission of group.permissions) {
        if (!covered.has(permission.code))
          group.capabilities?.push({
            id: permission.code,
            name: permission.label,
            description: permission.description ?? "Allow this action.",
            codes: [permission.code],
            risk: permission.risk ?? "standard",
          })
      }
      return {
        ...group,
        permissions: group.permissions.sort((a, b) =>
          a.label.localeCompare(b.label)
        ),
        capabilities: group.capabilities?.sort((a, b) =>
          a.name.localeCompare(b.name)
        ),
      }
    })
}
