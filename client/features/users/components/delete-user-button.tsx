"use client"

import { useId, useRef, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Trash2 } from "lucide-react"
import { toast } from "sonner"
import { useRouter } from "next/navigation"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  applicationKeys,
  coordinatorKeys,
} from "@/features/coordinators/hooks/use-coordinators"
import { membershipKeys } from "@/features/organization-memberships/hooks/use-memberships"
import { organizationRequestKeys } from "@/features/organization-requests/hooks/use-organization-requests"
import { recordKeys } from "@/features/portfolio-records/hooks"
import { testimonialKeys } from "@/features/testimonials/hooks/use-testimonials"
import { consentKeys } from "@/features/volunteer-consents/hooks/use-volunteer-consents"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { deleteManagedUser } from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import type { ManagedUser } from "@/features/users/types/managed-user"

export function DeleteUserButton({
  user,
  compact = false,
  onDeleted,
}: {
  user: ManagedUser
  compact?: boolean
  onDeleted?: () => void
}) {
  const permission = usePermissions(),
    current = useCurrentUser(),
    client = useQueryClient()
  const router = useRouter()
  const [open, setOpen] = useState(false),
    [email, setEmail] = useState(""),
    [reason, setReason] = useState(""),
    [error, setError] = useState("")
  const id = useId(),
    lock = useRef(false)
  const mutation = useMutation({
    mutationFn: (input: { confirmation_email: string; reason: string }) =>
      deleteManagedUser(user.id, input),
  })
  const protectedAccount =
    current.data?.id === user.id || Boolean(user.roleCodes?.includes("ADMIN"))
  const valid =
    email.trim().toLowerCase() === user.email.toLowerCase() &&
    reason.trim().length >= 3 &&
    reason.trim().length <= 1000
  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!valid || lock.current || mutation.isPending) return
    lock.current = true
    setError("")
    try {
      await mutation.mutateAsync({
        confirmation_email: email.trim(),
        reason: reason.trim(),
      })
      await client.cancelQueries({ queryKey: userQueryKeys.all })
      client.setQueryData<ManagedUser[]>(userQueryKeys.managed(), (rows) =>
        rows?.filter((row) => row.id !== user.id)
      )
      client.removeQueries({
        queryKey: userQueryKeys.detail(user.id),
        exact: true,
      })
      setOpen(false)
      onDeleted?.()
      toast.success(
        "User deleted. The reason has been recorded in Audit Logs.",
        {
          action: permission.can("audit_logs.read")
            ? {
                label: "View audit logs",
                onClick: () => router.push("/dashboard/audit-logs"),
              }
            : undefined,
        }
      )
      await Promise.all(
        [
          userQueryKeys.all,
          ["management", "volunteers"],
          coordinatorKeys.all,
          membershipKeys.all,
          consentKeys.all,
          applicationKeys.all,
          organizationRequestKeys.all,
          recordKeys,
          testimonialKeys.all,
          ["audit-logs"],
        ].map((queryKey) => client.invalidateQueries({ queryKey }))
      )
    } catch (problem) {
      setError(
        problem instanceof Error
          ? problem.message
          : "Could not delete this user."
      )
    } finally {
      lock.current = false
    }
  }
  if (!permission.can("users.delete")) return null
  return (
    <>
      <Button
        type="button"
        variant={compact ? "ghost" : "destructive"}
        size={compact ? "icon-sm" : "default"}
        disabled={protectedAccount || mutation.isPending || current.isPending}
        aria-label={`Delete ${user.fullName}`}
        title={
          protectedAccount
            ? "Your account and administrator accounts are protected from deletion"
            : `Delete ${user.fullName}`
        }
        onClick={() => {
          setEmail("")
          setReason("")
          setError("")
          setOpen(true)
        }}
      >
        <Trash2 className="size-4" />
        {!compact && "Delete User"}
      </Button>
      <AlertDialog
        open={open}
        onOpenChange={(next) => {
          if (!mutation.isPending && !lock.current) setOpen(next)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup className="max-h-[calc(100svh-2rem)] overflow-y-auto">
            <AlertDialogTitle>Delete user account?</AlertDialogTitle>
            <AlertDialogDescription>
              Delete {user.fullName} ({user.email}) from user management and
              revoke access. Any active coordinator assignments will end. Their
              submissions will leave review queues and be retained with audit
              records. This account cannot be reactivated. Your reason will be
              retained in Audit Logs.
            </AlertDialogDescription>
            <form
              onSubmit={(event) => void submit(event)}
              className="space-y-4"
            >
              <fieldset disabled={mutation.isPending} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor={`${id}-reason`}>Reason for deletion *</Label>
                  <Textarea
                    id={`${id}-reason`}
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    minLength={3}
                    maxLength={1000}
                    required
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor={`${id}-email`}>
                    Type the user&apos;s email to confirm *
                  </Label>
                  <Input
                    id={`${id}-email`}
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    autoComplete="off"
                    inputMode="email"
                    maxLength={255}
                    required
                  />
                </div>
              </fieldset>
              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
              <div className="flex flex-wrap justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  disabled={mutation.isPending}
                  onClick={() => setOpen(false)}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="destructive"
                  disabled={!valid || mutation.isPending}
                  loading={mutation.isPending}
                >
                  Delete User
                </Button>
              </div>
            </form>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </>
  )
}
