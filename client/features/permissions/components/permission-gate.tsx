"use client"

import type { ReactNode } from "react"

import { Button } from "@/components/ui/button"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import type {
  PermissionCode,
  PermissionMatchMode,
} from "@/features/permissions/types/permission"

type PermissionGateProps = {
  permissions: PermissionCode | readonly PermissionCode[]
  mode?: PermissionMatchMode
  children: ReactNode
  fallback?: ReactNode
  deniedFallback?: ReactNode
}

export function PermissionGate({
  permissions,
  mode = "all",
  children,
  fallback,
  deniedFallback,
}: PermissionGateProps) {
  const access = usePermissions()

  if (access.isLoading) {
    return (
      fallback ?? (
        <div role="status" className="p-6 text-sm text-muted-foreground">
          Loading access...
        </div>
      )
    )
  }

  if (access.isError) {
    return (
      fallback ?? (
        <section className="grid min-h-48 place-items-center p-6 text-center">
          <div>
            <h2 className="font-semibold">Unable to verify access</h2>
            <p role="alert" className="mt-2 text-sm text-muted-foreground">
              {access.error?.message ?? "Please try again."}
            </p>
            <Button
              type="button"
              variant="outline"
              className="mt-4"
              onClick={() => void access.refetch()}
            >
              Try again
            </Button>
          </div>
        </section>
      )
    )
  }

  if (!access.can(permissions, mode)) {
    return (
      deniedFallback ?? (
        <section
          role="alert"
          className="grid min-h-48 place-items-center p-6 text-center"
        >
          <div>
            <h2 className="font-semibold">
              You don&apos;t have access to this page
            </h2>
            <p className="mt-2 text-sm text-muted-foreground">
              Contact an administrator if you need access.
            </p>
          </div>
        </section>
      )
    )
  }

  return children
}
