"use client"

import { useEffect, useId, useState, type FormEvent } from "react"
import { useMutation } from "@tanstack/react-query"
import { UserRound } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"
import { Button } from "@/components/ui/button"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { RecordPage } from "@/features/management/components/record-page"
import { managementError } from "@/features/management/lib/workflow"
import { useRefreshAccount } from "@/features/account/hooks/use-account"
import { updatePortfolioPersonal } from "../api"
import type { Portfolio } from "../types"

const bioSchema = z.string().trim().max(2000)

export function PortfolioBioForm({
  data,
  onClose,
}: {
  data: Portfolio
  onClose: () => void
}) {
  const id = useId()
  const [original] = useState(() => data.profile?.bio ?? "")
  const [bio, setBio] = useState(original)
  const [error, setError] = useState("")
  const [discarding, setDiscarding] = useState(false)
  const refresh = useRefreshAccount()
  const mutation = useMutation({
    mutationFn: (value: string | null) =>
      updatePortfolioPersonal({ bio: value }),
    onSuccess: async () => {
      await refresh()
      toast.success("Your bio has been saved.")
      onClose()
    },
  })
  const dirty = bio !== original

  useEffect(() => {
    if (!dirty) return
    const preventDiscard = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = ""
    }
    window.addEventListener("beforeunload", preventDiscard)
    return () => window.removeEventListener("beforeunload", preventDiscard)
  }, [dirty])

  function close() {
    if (mutation.isPending) return
    if (dirty) setDiscarding(true)
    else onClose()
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (mutation.isPending) return
    const result = bioSchema.safeParse(bio)
    if (!result.success) {
      setError(result.error.issues[0]?.message ?? "Enter a shorter bio.")
      return
    }
    setError("")
    mutation.mutate(result.data || null)
  }

  return (
    <>
      <RecordPage
        title="Edit your bio"
        description="Write a short introduction for your profile."
        icon={UserRound}
        onClose={close}
        pending={mutation.isPending}
      >
        <form className="space-y-5" onSubmit={submit}>
          <div className="space-y-2">
            <Label htmlFor={id}>Bio</Label>
            <Textarea
              id={id}
              value={bio}
              onChange={(event) => {
                setBio(event.target.value)
                setError("")
              }}
              maxLength={2000}
              rows={7}
              disabled={mutation.isPending}
              aria-invalid={Boolean(error)}
              aria-describedby={`${id}-help${error ? ` ${id}-error` : ""}`}
              placeholder="Share a little about yourself, your interests or what motivates you."
            />
            <div className="flex flex-wrap justify-between gap-2 text-xs text-muted-foreground">
              <p id={`${id}-help`}>
                Coordinators and authorized programme staff can see your bio.
              </p>
              <p aria-live="polite">
                {bio.length.toLocaleString()} / 2,000 characters
              </p>
            </div>
            {error && (
              <p
                id={`${id}-error`}
                role="alert"
                className="text-xs text-destructive"
              >
                {error}
              </p>
            )}
          </div>
          {mutation.isError && (
            <p role="alert" className="text-sm text-destructive">
              {managementError(mutation.error)}
            </p>
          )}
          <div className="flex justify-end gap-3 border-t pt-5">
            <Button
              type="button"
              variant="outline"
              onClick={close}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={mutation.isPending || !dirty || Boolean(error)}
            >
              {mutation.isPending ? "Saving…" : "Save bio"}
            </Button>
          </div>
        </form>
      </RecordPage>
      <AlertDialog open={discarding} onOpenChange={setDiscarding}>
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>Discard your changes?</AlertDialogTitle>
            <AlertDialogDescription>
              Your unsaved bio changes will be lost.
            </AlertDialogDescription>
            <div className="flex justify-end gap-3">
              <Button
                type="button"
                variant="outline"
                onClick={() => setDiscarding(false)}
              >
                Keep editing
              </Button>
              <Button type="button" variant="destructive" onClick={onClose}>
                Discard changes
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </>
  )
}
