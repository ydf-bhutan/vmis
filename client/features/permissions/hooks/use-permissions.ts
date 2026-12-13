import { useMemo } from "react"

import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { isTransientApiError } from "@/lib/api/http"
import type {
  PermissionCode,
  PermissionMatchMode,
} from "@/features/permissions/types/permission"
import { hasPermissions } from "@/features/permissions/lib/authorization"

const NO_PERMISSIONS: readonly PermissionCode[] = []

export function usePermissions() {
  const currentUser = useCurrentUser()
  const isError =
    currentUser.isError &&
    (!currentUser.data || !isTransientApiError(currentUser.error))
  const permissions = isError
    ? NO_PERMISSIONS
    : (currentUser.data?.permissions ?? NO_PERMISSIONS)
  const permissionSet = useMemo(() => new Set(permissions), [permissions])

  function can(
    requiredPermissions: PermissionCode | readonly PermissionCode[],
    mode: PermissionMatchMode = "all"
  ) {
    return hasPermissions(permissionSet, requiredPermissions, mode)
  }

  return {
    can,
    permissions,
    isLoading: currentUser.isPending,
    isError,
    error: currentUser.error,
    refetch: currentUser.refetch,
  }
}
