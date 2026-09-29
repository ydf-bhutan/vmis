"use client"

import type { ReactNode } from "react"

import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import type {
  PermissionCode,
  PermissionMatchMode,
} from "@/features/permissions/types/permission"

type CanProps = {
  permission: PermissionCode | readonly PermissionCode[]
  mode?: PermissionMatchMode
  children: ReactNode
  fallback?: ReactNode
}

export function Can({
  permission,
  mode = "all",
  children,
  fallback = null,
}: CanProps) {
  const access = usePermissions()

  if (access.isLoading || access.isError || !access.can(permission, mode)) {
    return fallback
  }

  return children
}
