"use client"

import type { ReactNode } from "react"
import { ClipboardList } from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { canApplyAsCoordinator } from "../lib/participation-step"

export const administratorNotice = {
  title: "Administrators can't apply as coordinators",
  description:
    "An administrator account cannot hold a coordinator appointment. To coordinate, use a separate account or ask another administrator to change your role.",
}

/** Shows the form only to people whose application could be approved. */
export function CoordinatorApplicantGate({
  children,
}: {
  children: ReactNode
}) {
  const { data: user } = useCurrentUser()
  if (user && !canApplyAsCoordinator(user.role_codes ?? []))
    return <EmptyState icon={ClipboardList} {...administratorNotice} />
  return children
}
