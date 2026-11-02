"use client"

import { useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { RecordPage } from "@/features/management/components/record-page"
import { Choice } from "@/features/locations/components/management-controls"
import { publicCatalog } from "@/features/registration/api/registration-api"
import type { DirectoryItem } from "@/features/registration/types/api"
import { managementError } from "@/features/management/lib/workflow"
import { useRefreshAccount } from "../hooks/use-account"
import { updateMyVolunteerTerm } from "../api/account-api"
import type { VolunteerProfile } from "../types/account"

export function VolunteerTermEditor({
  profile,
  onClose,
}: {
  profile: VolunteerProfile | null
  onClose: () => void
}) {
  const [value, setValue] = useState(profile?.volunteer_term_id ?? "")
  const refresh = useRefreshAccount()
  const terms = useQuery({
    queryKey: ["account", "volunteer-terms"],
    queryFn: ({ signal }) =>
      publicCatalog<DirectoryItem>("/public/volunteer-terms", signal),
    staleTime: 60_000,
  })
  const mutation = useMutation({
    mutationFn: updateMyVolunteerTerm,
    onSuccess: async () => {
      await refresh()
      toast.success("Your volunteer term has been updated.")
      onClose()
    },
  })
  const options = terms.data ?? []
  const available =
    profile?.volunteer_term_id &&
    profile.volunteer_term &&
    !options.some((row) => row.id === profile.volunteer_term_id)
      ? [
          {
            id: profile.volunteer_term_id,
            name: `${profile.volunteer_term} (current)`,
          },
          ...options,
        ]
      : options
  return (
    <RecordPage
      title="Volunteer preferences"
      description="Choose the volunteer term that suits your availability."
      onClose={onClose}
      pending={mutation.isPending}
    >
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault()
          if (mutation.isPending || terms.isPending || terms.isError) return
          mutation.mutate(value || null)
        }}
      >
        <Choice
          label="Volunteer term"
          value={value || "none"}
          onChange={(next) => setValue(next === "none" ? "" : next)}
          disabled={terms.isPending || terms.isError || mutation.isPending}
          options={[
            { value: "none", label: "Not specified" },
            ...available.map((row) => ({ value: row.id, label: row.name })),
          ]}
        />
        {terms.isError && (
          <p role="alert" className="text-sm text-destructive">
            Volunteer terms could not be loaded.{" "}
            <Button
              type="button"
              variant="ghost"
              onClick={() => void terms.refetch()}
            >
              Retry
            </Button>
          </p>
        )}
        {mutation.isError && (
          <p role="alert" className="text-sm text-destructive">
            {managementError(mutation.error)}
          </p>
        )}
        <div className="flex justify-end gap-3">
          <Button
            type="button"
            variant="outline"
            disabled={mutation.isPending}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            disabled={
              terms.isPending ||
              terms.isError ||
              mutation.isPending ||
              value === (profile?.volunteer_term_id ?? "")
            }
          >
            {mutation.isPending ? "Saving…" : "Save changes"}
          </Button>
        </div>
      </form>
    </RecordPage>
  )
}
