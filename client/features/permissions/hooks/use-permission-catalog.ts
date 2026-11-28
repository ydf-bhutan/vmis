import { useQuery } from "@tanstack/react-query"

import { rolePermissionKeys } from "@/features/permissions/api/query-keys"
import { getPermissionCatalog } from "@/features/permissions/api/rbac-api"

export function usePermissionCatalog(enabled = true) {
  return useQuery({
    queryKey: rolePermissionKeys.permissions(),
    queryFn: getPermissionCatalog,
    enabled: enabled && typeof window !== "undefined",
  })
}
