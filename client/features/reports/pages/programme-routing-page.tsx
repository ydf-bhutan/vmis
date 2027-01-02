"use client"

import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { FileText, Route } from "lucide-react"
import { toast } from "sonner"

import { FormActions } from "@/components/form-actions"
import {
  SettingOptions,
  SettingsError,
  SettingsNote,
  SettingsPage,
  SettingsSection,
} from "@/components/settings"
import { useFormChanges } from "@/hooks/use-form-changes"
import { QueryState } from "@/features/management/components/workflow-ui"
import { managementError } from "@/features/management/lib/workflow"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { programmeData, type Routing, type RoutingMode } from "../programme-api"

const routes = [
  {
    value: "VIA_DZONGKHAG",
    label: "Through the Dzongkhag coordinator",
    description:
      "The Dzongkhag coordinator sees each report first, then forwards it to administrators or includes it in a Dzongkhag summary.",
  },
  {
    value: "DIRECT_TO_ADMIN",
    label: "Directly to administrators",
    description:
      "Administrators receive each cluster report as soon as it is submitted.",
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
    <SettingsPage
      title="Report routing"
      icon={Route}
      description="Choose who receives the reports that cluster coordinators submit."
    >
      <QueryState
        loading={query.isPending}
        error={query.data ? undefined : query.error}
        retry={() => void query.refetch()}
      >
        {query.data && (
          <form
            className="space-y-6"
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
            <SettingsSection
              title="Cluster reports"
              icon={FileText}
              description="Decide whether a Dzongkhag coordinator checks cluster reports before administrators receive them."
            >
              <SettingOptions<RoutingMode>
                id="cluster-report-destination"
                label="Send new cluster reports"
                value={selection ?? query.data.mode}
                options={routes}
                disabled={mutation.isPending}
                onChange={setSelection}
              />
              <SettingsNote>
                <p>
                  Only reports submitted after you save follow the new route.
                  Reports already submitted keep their original one.
                </p>
                <p>
                  Annual Work Plans and Dzongkhag summaries always go to
                  administrators.
                </p>
              </SettingsNote>
            </SettingsSection>
            {mutation.isError && (
              <SettingsError
                message={managementError(mutation.error)}
                onReload={async () => {
                  await query.refetch()
                  mutation.reset()
                }}
              />
            )}
            <FormActions
              changes={changes}
              pending={mutation.isPending}
              submitLabel="Save settings"
            />
          </form>
        )}
      </QueryState>
    </SettingsPage>
  )
}
