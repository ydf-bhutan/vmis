export const rolePermissionKeys = {
  all: ["role-permission"] as const,
  roles: () => [...rolePermissionKeys.all, "roles"] as const,
  permissions: () => [...rolePermissionKeys.all, "permissions"] as const,
}
