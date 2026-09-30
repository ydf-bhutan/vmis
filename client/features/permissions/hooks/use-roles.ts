import { useQuery } from "@tanstack/react-query"

import { rolePermissionKeys } from "@/features/permissions/api/query-keys"
import { getRoles } from "@/features/permissions/api/rbac-api"

export function useRoles() {
  return useQuery({
    queryKey: rolePermissionKeys.roles(),
    queryFn: getRoles,
    enabled: typeof window !== "undefined",
  })
}
