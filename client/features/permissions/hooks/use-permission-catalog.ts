import { useQuery } from "@tanstack/react-query"

import { rolePermissionKeys } from "@/features/permissions/api/query-keys"
import { getPermissionCatalog } from "@/features/permissions/api/rbac-api"

export function usePermissionCatalog() {
  return useQuery({
    queryKey: rolePermissionKeys.permissions(),
    queryFn: getPermissionCatalog,
    enabled: typeof window !== "undefined",
  })
}
