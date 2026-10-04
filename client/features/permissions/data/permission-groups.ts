import type { PermissionCode } from "@/features/permissions/types/permission"
import type { Permission } from "@/features/permissions/types/permission"

export const permissionGroups: {
  title: string
  permissions: { code: PermissionCode; label: string }[]
}[] = [
  {
    title: "User Management",
    permissions: [
      { code: "users.read", label: "View Users" },
      { code: "users.create", label: "Create Users" },
      { code: "users.deactivate", label: "Activate / Deactivate Users" },
      { code: "roles.assign", label: "Manage Roles & Permissions" },
      { code: "users.update", label: "Update User Accounts" },
      { code: "roles.read", label: "View Roles" },
      { code: "roles.create", label: "Create Roles" },
      { code: "roles.update", label: "Update Roles" },
      { code: "permissions.read", label: "View Permission Catalog" },
    ],
  },
  {
    title: "Organization & Administration",
    permissions: [
      { code: "settings.read", label: "View Organization Settings" },
      { code: "settings.update", label: "Manage Organization Settings" },
      { code: "reports.read", label: "View Reports" },
    ],
  },
  {
    title: "Event Management",
    permissions: [
      { code: "activities.read", label: "View Activities" },
      { code: "activities.create", label: "Create Activities" },
      { code: "activities.update", label: "Update Activities" },
      { code: "activities.delete", label: "Delete Activities" },
      { code: "registrations.read", label: "View Registrations" },
      { code: "registrations.create", label: "Manage Registrations" },
      { code: "registrations.cancel", label: "Cancel Registrations" },
      { code: "checkins.read", label: "View Attendance" },
      { code: "checkins.record", label: "Record Attendance" },
      { code: "hours.read", label: "View Volunteer Hours" },
      { code: "hours.verify", label: "Verify Volunteer Hours" },
      { code: "profile.read", label: "View Volunteer Profiles" },
      { code: "profile.update", label: "Update Volunteer Profiles" },
    ],
  },
]

export function getPermissionGroups(catalog: Permission[]) {

  const catalogByCode = new Map(
    catalog.map((permission) => [permission.code, permission])
  )
  const knownCodes = new Set<PermissionCode>()
  const groups = permissionGroups
    .map((group) => ({
      title: group.title,
      permissions: group.permissions.flatMap((item) => {
        const catalogPermission = catalogByCode.get(item.code)
        if (!catalogPermission) return []
        knownCodes.add(item.code)
        return [{ ...item, label: item.label || catalogPermission.name }]
      }),
    }))
    .filter((group) => group.permissions.length > 0)

  const ungrouped = catalog.filter(
    (permission) => !knownCodes.has(permission.code)
  )
  if (ungrouped.length) {
    groups.push({
      title: "Other Permissions",
      permissions: ungrouped.map((permission) => ({
        code: permission.code,
        label: permission.name,
      })),
    })
  }
  return groups
}
