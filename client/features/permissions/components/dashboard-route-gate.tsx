"use client"
import type { ReactNode } from "react"
import { usePathname } from "next/navigation"
import { PermissionGate } from "./permission-gate"
import { dashboardRouteAccess } from "../lib/route-access"

export function DashboardRouteGate({ children }: { children: ReactNode }) {
  const access = dashboardRouteAccess(usePathname())
  if (access?.self) return children
  return (
    <PermissionGate
      permissions={access?.all ?? access?.any ?? []}
      mode={access?.any ? "any" : "all"}
    >
      {children}
    </PermissionGate>
  )
}
