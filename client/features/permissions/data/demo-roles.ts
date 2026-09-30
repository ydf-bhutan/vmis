import type { PermissionCode } from "@/features/permissions/types/permission"
import type { Permission } from "@/features/permissions/types/permission"
import type { Role } from "@/features/permissions/types/role"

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

export function getPermissionGroups(catalog?: Permission[]) {
  if (!catalog?.length) return permissionGroups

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

const allPermissionCodes = permissionGroups.flatMap((group) =>
  group.permissions.map((permission) => permission.code)
)

export const demoRoles: Role[] = [
  {
    id: "role-admin",
    code: "ADMIN",
    name: "Admin",
    description:
      "Manage users, roles, master data, organizations, events, and reports.",
    is_system_role: true,
    is_active: true,
    permissions: allPermissionCodes,
  },
  {
    id: "role-cluster-coordinator",
    code: "CLUSTER_COORDINATOR",
    name: "Cluster Coordinator",
    description:
      "Manage school volunteers, events, attendance, skills, achievements, and participation.",
    is_system_role: false,
    is_active: true,
    permissions: [
      "users.read",
      "activities.read",
      "activities.create",
      "activities.update",
      "registrations.read",
      "registrations.create",
      "checkins.read",
      "checkins.record",
      "hours.read",
      "reports.read",
    ],
  },
  {
    id: "role-dzongkhag-coordinator",
    code: "DZONGKHAG_COORDINATOR",
    name: "Dzongkhag Coordinator",
    description:
      "Coordinate schools, volunteers, events, attendance, and local reports.",
    is_system_role: false,
    is_active: true,
    permissions: [
      "users.read",
      "users.create",
      "activities.read",
      "activities.create",
      "activities.update",
      "registrations.read",
      "registrations.create",
      "checkins.read",
      "checkins.record",
      "hours.read",
      "hours.verify",
      "reports.read",
      "settings.read",
    ],
  },
  {
    id: "role-volunteer",
    code: "VOLUNTEER",
    name: "Volunteer",
    description:
      "Manage a personal profile, browse activities, and track volunteer participation.",
    is_system_role: false,
    is_active: true,
    permissions: [
      "activities.read",
      "registrations.read",
      "registrations.create",
      "registrations.cancel",
      "hours.read",
      "profile.read",
      "profile.update",
    ],
  },
]
