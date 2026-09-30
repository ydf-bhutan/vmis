import type { ReactNode } from "react"

import { AuthGate } from "@/features/auth/components/auth-gate"
import { DashboardShell } from "@/features/dashboard/components/dashboard-shell"

export default function DashboardLayout({
  children,
}: Readonly<{ children: ReactNode }>) {
  return (
    <AuthGate>
      <DashboardShell>{children}</DashboardShell>
    </AuthGate>
  )
}
