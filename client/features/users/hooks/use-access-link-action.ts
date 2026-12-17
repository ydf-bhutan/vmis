"use client"

import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Mail } from "lucide-react"
import { toast } from "sonner"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { resendManagedUserAccessLink } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import type { AccountAction } from "@/features/users/components/account-actions"
import type { ManagedUser } from "@/features/users/types/managed-user"

/** Invitation for pending accounts, recovery for active ones, nothing otherwise. */
export function useAccessLinkAction(user?: ManagedUser): AccountAction | null {
  const access = usePermissions()
  const client = useQueryClient()
  const status = user?.apiStatus
  const mutation = useMutation({
    mutationFn: () => {
      if (!user || (status !== "PENDING" && status !== "ACTIVE"))
        throw new Error("Activate this account before sending an access link.")
      return resendManagedUserAccessLink(user.id, status)
    },
    onSuccess: async (result) => {
      toast.success(
        result.purpose === "RECOVERY"
          ? `Recovery link sent to ${result.sent_to}.`
          : `Invitation sent to ${result.sent_to}.`
      )
      await client.invalidateQueries({ queryKey: userQueryKeys.all })
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not send the account access link."
      ),
  })
  const pending = status === "PENDING"
  if (
    (!pending && status !== "ACTIVE") ||
    !access.can(
      pending ? "users.resend_invitation" : "users.send_recovery_link"
    )
  )
    return null
  return {
    label: pending ? "Resend invitation" : "Send recovery link",
    icon: Mail,
    onSelect: () => mutation.mutate(),
    pending: mutation.isPending,
  }
}
