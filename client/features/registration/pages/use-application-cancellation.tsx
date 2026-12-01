"use client"

import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import {
  AlertDialog,
  AlertDialogPortal,
  AlertDialogBackdrop,
  AlertDialogPopup,
  AlertDialogTitle,
  AlertDialogDescription,
} from "@/components/ui/alert-dialog"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  registrationRequest,
  setRegistrationOwner,
} from "../api/registration-api"
import type { Application } from "../types/api"
import { myApplicationKey } from "../hooks/use-my-onboarding"

export function useApplicationCancellation() {
  const client = useQueryClient()
  const { data: user } = useCurrentUser()
  const [cancelled, setCancelled] = useState<string | null>(null)
  async function refresh() {
    await client.invalidateQueries({
      queryKey: ["my-coordinator-applications", user?.id],
    })
    await client.invalidateQueries({ queryKey: ["onboarding", user?.id] })
  }
  const cancel = useMutation({
    mutationFn: (id: string) => {
      if (!user) throw new Error("Sign in again to continue.")
      setRegistrationOwner(user.id)
      return registrationRequest<Application>(
        `/me/coordinator-applications/${id}/cancel`,
        "POST"
      )
    },
    onSuccess: async (application, id) => {
      setCancelled(null)
      client.setQueryData(myApplicationKey(user?.id, id), application)
      await refresh()
      toast.success("Application cancelled.")
    },
  })
  const cancellationDialog = (
    <AlertDialog
      open={cancelled !== null}
      onOpenChange={(open) => {
        if (!open && !cancel.isPending) setCancelled(null)
      }}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup>
          <AlertDialogTitle>Cancel this application?</AlertDialogTitle>
          <AlertDialogDescription>
            This ends the current application. Your account and volunteer
            participation remain available.
          </AlertDialogDescription>
          {cancel.isError && <p role="alert">{cancel.error.message}</p>}
          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              disabled={cancel.isPending}
              onClick={() => setCancelled(null)}
            >
              Keep application
            </Button>
            <Button
              variant="destructive"
              disabled={cancel.isPending}
              onClick={() => cancelled && cancel.mutate(cancelled)}
            >
              Cancel application
            </Button>
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
  return {
    cancellationDialog,
    requestCancellation: (id: string) => {
      cancel.reset()
      setCancelled(id)
    },
  }
}
