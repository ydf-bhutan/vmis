export const rolePermissionKeys = {
  all: ["role-permission"] as const,
  roles: () => [...rolePermissionKeys.all, "roles"] as const,
  role: (roleId: string) => [...rolePermissionKeys.all, "role", roleId] as const,
  permissions: () => [...rolePermissionKeys.all, "permissions"] as const,
}
