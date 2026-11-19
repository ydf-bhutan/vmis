"use client"

import { useRouter } from "next/navigation"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  OrganizationDetails,
  RecordEditorLoader,
} from "@/features/organizations/pages/organizations-page"
import { useOrganization } from "@/features/organizations/hooks/use-organizations"

export function ManagedOrganizationPage({
  id,
  edit = false,
}: {
  id: string
  edit?: boolean
}) {
  const router = useRouter()
  const detail = `/dashboard/my-organizations/manage/${encodeURIComponent(id)}`
  const query = useOrganization(edit ? id : "")
  return (
    <PermissionGate
      permissions={
        edit
          ? ["organizations.update", "organizations.update_scoped"]
          : ["organizations.read", "organizations.read_scoped"]
      }
      mode="any"
    >
      <main
        className={`mx-auto w-full min-w-0 p-5 sm:p-7 lg:p-8 ${edit ? "max-w-[900px]" : "max-w-[1150px]"}`}
      >
        {edit ? (
          <RecordEditorLoader
            query={query}
            onClose={() => router.push(detail)}
          />
        ) : (
          <OrganizationDetails
            id={id}
            onClose={() => router.push("/dashboard/my-organizations")}
            onEdit={() => router.push(`${detail}/edit`)}
          />
        )}
      </main>
    </PermissionGate>
  )
}
