"use client"

import { BadgeCheck } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { IssuedCertificatesTable } from "@/features/events/components/issued-certificates-table"
import { PermissionGate } from "@/features/permissions/components/permission-gate"

export function IssuedCertificatesPage() {
  return (
    <PermissionGate permissions="certificates.revoke">
      <main className="mx-auto w-full max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8">
        <div className="space-y-1">
          <PageTitle icon={BadgeCheck}>Issued certificates</PageTitle>
          <p className="text-sm text-muted-foreground">
            Find any event or badge certificate, open its public check, or
            revoke one that was issued in error.
          </p>
        </div>
        <IssuedCertificatesTable />
      </main>
    </PermissionGate>
  )
}
