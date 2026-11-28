"use client"

import { useParams } from "next/navigation"

import { RoleFormPage } from "@/features/permissions/pages/role-form-page"

export default function Page() {
  const params = useParams<{ roleId: string }>()
  return <RoleFormPage mode="edit" roleId={params.roleId} />
}
