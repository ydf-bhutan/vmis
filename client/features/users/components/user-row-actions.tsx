"use client"

import { useState } from "react"
import { Eye, Pencil, Trash2 } from "lucide-react"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useAccessLinkAction } from "@/features/users/hooks/use-access-link-action"
import type { ManagedUser } from "@/features/users/types/managed-user"
import { AccountActionsMenu, type AccountAction } from "./account-actions"
import { DeleteUserDialog, useUserDeletion } from "./delete-user-dialog"

export function UserRowActions({ user }: { user: ManagedUser }) {
  const access = usePermissions()
  const accessLink = useAccessLinkAction(user)
  const deletion = useUserDeletion(user)
  const [deleting, setDeleting] = useState(false)
  const href = `/dashboard/users/${encodeURIComponent(user.id)}`
  const actions: AccountAction[] = [{ label: "View details", icon: Eye, href }]
  if (access.can(["users.update", "roles.assign"]))
    actions.push({
      label: "Edit details",
      icon: Pencil,
      href: `${href}?edit=true`,
    })
  if (accessLink) actions.push(accessLink)
  if (deletion.visible && !deletion.disabled)
    actions.push({
      label: "Delete account",
      icon: Trash2,
      onSelect: () => setDeleting(true),
      destructive: true,
    })
  return (
    <>
      <AccountActionsMenu actions={actions} rowName={user.fullName} />
      <DeleteUserDialog
        user={user}
        open={deleting}
        onOpenChange={setDeleting}
      />
    </>
  )
}
