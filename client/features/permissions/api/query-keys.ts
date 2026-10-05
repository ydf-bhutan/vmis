export const rolePermissionKeys = {
  all: ["role-permission"] as const,
  roles: () => [...rolePermissionKeys.all, "roles"] as const,
  role: (roleId: string) => [...rolePermissionKeys.roles(), roleId] as const,
  permissions: () => [...rolePermissionKeys.all, "permissions"] as const,
}
