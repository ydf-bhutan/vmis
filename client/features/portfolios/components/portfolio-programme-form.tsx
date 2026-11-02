"use client"
import { useState, type FormEvent } from "react"
import { useMutation } from "@tanstack/react-query"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { managementError } from "@/features/management/lib/workflow"
import { useRefreshAccount } from "@/features/account/hooks/use-account"
import { RecordPage } from "@/features/management/components/record-page"
import { updatePortfolioParticipation } from "../api"
import { programmeDraft, programmeInput } from "../lib/programme-draft"
import { ProgrammeFields } from "./programme-fields"
import type { Portfolio } from "../types"

export function PortfolioProgrammeForm({
  data,
  onClose,
}: {
  data: Portfolio
  onClose: () => void
}) {
  const refresh = useRefreshAccount()
  const [draft, setDraft] = useState(() => programmeDraft(data))
  const mutation = useMutation({
    mutationFn: () => updatePortfolioParticipation(programmeInput(data, draft)),
    onSuccess: async () => {
      await refresh()
      toast.success("Your programme details have been saved.")
      onClose()
    },
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    if (!mutation.isPending) mutation.mutate()
  }
  return (
    <RecordPage
      title="Edit experience & involvement"
      description="Tell us about your interests, experience and availability."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form className="space-y-5" onSubmit={submit}>
        <ProgrammeFields
          data={data}
          draft={draft}
          onChange={(field, value) =>
            setDraft((current) => ({ ...current, [field]: value }))
          }
          disabled={mutation.isPending}
        />
        {mutation.isError && (
          <p role="alert" className="text-sm text-destructive">
            {managementError(mutation.error)}
          </p>
        )}
        <div className="flex justify-end gap-3">
          <Button
            type="button"
            variant="outline"
            onClick={onClose}
            disabled={mutation.isPending}
          >
            Cancel
          </Button>
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving…" : "Save programme details"}
          </Button>
        </div>
      </form>
    </RecordPage>
  )
}
