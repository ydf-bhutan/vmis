import { useQuery } from "@tanstack/react-query"

import { rolePermissionKeys } from "@/features/permissions/api/query-keys"
import { getRole, getRoles } from "@/features/permissions/api/rbac-api"

export function useRoles() {
  return useQuery({
    queryKey: rolePermissionKeys.roles(),
    queryFn: getRoles,
    enabled: typeof window !== "undefined",
  })
}

export function useRole(roleId: string) {
  return useQuery({
    queryKey: rolePermissionKeys.role(roleId),
    queryFn: () => getRole(roleId),
    enabled: typeof window !== "undefined" && Boolean(roleId),
  })
}
