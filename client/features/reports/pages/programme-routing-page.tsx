"use client"

import Link from "next/link"
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Settings2 } from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Skeleton } from "@/components/ui/skeleton"
import { managementError } from "@/features/management/lib/workflow"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { programmeData, type Routing, type RoutingMode } from "../programme-api"

const routes = [
  {
    value: "VIA_DZONGKHAG",
    label: "Through the Dzongkhag coordinator",
    description:
      "The Dzongkhag coordinator forwards each report to administrators or includes it in a Dzongkhag summary.",
  },
  {
    value: "DIRECT_TO_ADMIN",
    label: "Directly to administrators",
    description:
      "Administrators receive cluster reports as soon as they are submitted.",
  },
] as const

export function ProgrammeRoutingPage() {
  return (
    <PermissionGate permissions="reports.configure_routing">
      <RoutingPage />
    </PermissionGate>
  )
}

function RoutingPage() {
  const account = useCurrentUser().data?.id
  const key = ["programme-reports", account, "routing"]
  const client = useQueryClient()
  const [selection, setSelection] = useState<RoutingMode | null>(null)
  const query = useQuery({
    queryKey: key,
    enabled: Boolean(account),
    queryFn: ({ signal }) => programmeData<Routing>("/routing", { signal }),
  })
  const mutation = useMutation({
    mutationFn: (body: Routing) =>
      programmeData<Routing>("/routing", {
        method: "PUT",
        body: JSON.stringify(body),
      }),
    onSuccess: async (data) => {
      client.setQueryData(key, data)
      setSelection(null)
      toast.success("Report routing saved.")
      await client.invalidateQueries({
        queryKey: ["programme-reports", account, "options"],
      })
    },
  })
  // Choosing the saved route again leaves nothing to save.
  const changes = useFormChanges(
    selection === query.data?.mode ? null : selection,
    (next) => {
      setSelection(next)
      mutation.reset()
    }
  )
  return (
    <main className="mx-auto w-full max-w-[900px] space-y-6 p-5 sm:p-7 lg:p-8">
      <Button
        variant="outline"
        nativeButton={false}
        role="link"
        render={<Link href="/dashboard" />}
      >
        <ArrowLeft /> Back
      </Button>
      <div className="space-y-1">
        <PageTitle icon={Settings2}>Report routing</PageTitle>
        <p className="text-sm text-muted-foreground">
          Choose who receives new cluster reports.
        </p>
      </div>
      {query.isPending ? (
        <Skeleton className="h-36" />
      ) : query.isError ? (
        <div role="alert" className="space-y-2 text-sm">
          <p>Could not load report routing.</p>
          <Button variant="outline" onClick={() => void query.refetch()}>
            Try again
          </Button>
        </div>
      ) : (
        <form
          className="space-y-5"
          onSubmit={(event) => {
            event.preventDefault()
            if (
              selection &&
              selection !== query.data.mode &&
              !mutation.isPending
            )
              mutation.mutate({ ...query.data, mode: selection })
          }}
        >
          <fieldset disabled={mutation.isPending} className="min-w-0 space-y-3">
            <legend className="pb-3 text-base font-semibold">
              Cluster report destination
            </legend>
            <RadioGroup
              aria-label="Cluster report destination"
              value={selection ?? query.data.mode}
              onValueChange={(value) => setSelection(value as RoutingMode)}
              disabled={mutation.isPending}
              className="gap-3"
            >
              {routes.map((route) => (
                <Label
                  key={route.value}
                  className="flex cursor-pointer items-start gap-3 rounded-xl border bg-card p-4 has-[[data-checked]]:border-primary/50"
                >
                  <RadioGroupItem
                    value={route.value}
                    className="mt-0.5 shrink-0"
                  />
                  <span className="space-y-1">
                    <span className="block font-medium">{route.label}</span>
                    <span className="block text-sm font-normal text-muted-foreground">
                      {route.description}
                    </span>
                  </span>
                </Label>
              ))}
            </RadioGroup>
            <p className="text-sm text-muted-foreground">
              Annual Work Plans and Dzongkhag summaries always go to
              administrators. Existing submissions follow their original route.
            </p>
          </fieldset>
          {mutation.isError && (
            <div role="alert" className="space-y-2 text-sm text-destructive">
              <p>{managementError(mutation.error)}</p>
              <Button
                type="button"
                variant="outline"
                onClick={async () => {
                  await query.refetch()
                  mutation.reset()
                }}
              >
                Reload settings
              </Button>
            </div>
          )}
          <FormActions
            changes={changes}
            pending={mutation.isPending}
            submitLabel="Save settings"
          />
        </form>
      )}
    </main>
  )
}
