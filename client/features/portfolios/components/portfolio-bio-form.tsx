"use client"

import { useId, useState, type FormEvent } from "react"
import { useMutation } from "@tanstack/react-query"
import { UserRound } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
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
  const changes = useFormChanges(bio, (value) => {
    setBio(value)
    setError("")
    mutation.reset()
  })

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
    <RecordPage
      title="Edit your bio"
      description="Write a short introduction for your profile."
      icon={UserRound}
      onClose={onClose}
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
            placeholder="Share a little about yourself and what motivates you."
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
        <FormActions
          changes={changes}
          pending={mutation.isPending}
          saved={mutation.isSuccess}
          submitLabel="Save bio"
          disabled={Boolean(error)}
        />
      </form>
    </RecordPage>
  )
}
