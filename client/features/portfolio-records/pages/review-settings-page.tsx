"use client"

import { useState, type FormEvent } from "react"
import { useMutation } from "@tanstack/react-query"
import { BadgeCheck, Trophy } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import {
  SettingSelect,
  SettingSwitch,
  SettingsError,
  SettingsNotice,
  SettingsPage,
  SettingsSection,
} from "@/components/settings"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  QueryState,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import { managementError } from "@/features/management/lib/workflow"
import { ApiError } from "@/lib/api/http"
import {
  saveReviewPolicies,
  type ReviewDestination,
  type ReviewPolicies,
} from "../api"
import { useRefreshEvidence, useReviewPolicies } from "../hooks"

const destinations: {
  value: ReviewDestination
  label: string
  description: string
}[] = [
  {
    value: "COORDINATOR",
    label: "Relevant coordinator",
    description:
      "The coordinator of the person's primary Organization / Institution is asked first, then a Dzongkhag coordinator. Administrators review it when neither is available.",
  },
  {
    value: "ORGANIZATION_COORDINATOR",
    label: "Organization / Institution coordinator",
    description:
      "Coordinators of the person's primary active Organization / Institution review it. Administrators review it when none are available.",
  },
  {
    value: "AREA_COORDINATOR",
    label: "Dzongkhag coordinator",
    description:
      "The coordinator for the primary Organization / Institution's Dzongkhag reviews it, or for the person's current address if that is not known. Administrators review it when none are available.",
  },
  {
    value: "ADMIN",
    label: "Administrator",
    description:
      "Only administrators review it. Coordinators do not receive the request or see its evidence.",
  },
]
const schema = z.object({
  policies: z
    .array(
      z.object({
        kind: z.enum(["SKILL", "ACHIEVEMENT"]),
        verification_required: z.boolean(),
        review_destination: z.enum([
          "COORDINATOR",
          "ORGANIZATION_COORDINATOR",
          "AREA_COORDINATOR",
          "ADMIN",
        ]),
        version: z.number().int().min(1),
      })
    )
    .length(2),
})

export function PortfolioReviewSettingsPage() {
  return (
    <PermissionGate permissions="portfolio_records.settings.read">
      <SettingsContent />
    </PermissionGate>
  )
}
function SettingsContent() {
  const query = useReviewPolicies(true)
  const [generation, setGeneration] = useState(0)
  const canEdit = usePermissions().can("portfolio_records.settings.update")
  return (
    <SettingsPage
      title="Skills & achievement verification"
      icon={BadgeCheck}
      description="Choose whether skills and achievements are checked before they appear on profiles, and who checks them."
      viewOnly={Boolean(query.data) && !canEdit}
    >
      <QueryState
        loading={query.isPending}
        error={query.data ? undefined : query.error}
        retry={() => void query.refetch()}
      >
        {query.data && (
          <PolicyEditor
            key={generation}
            initial={query.data}
            canEdit={canEdit}
            onReload={async () => {
              const result = await query.refetch()
              if (result.error) throw result.error
              if (result.data) setGeneration((g) => g + 1)
            }}
          />
        )}
      </QueryState>
    </SettingsPage>
  )
}
function PolicyEditor({
  initial,
  canEdit,
  onReload,
}: {
  initial: ReviewPolicies
  canEdit: boolean
  onReload: () => Promise<void>
}) {
  const refresh = useRefreshEvidence()
  const [values, setValues] = useState(initial),
    [reloading, setReloading] = useState(false),
    [validation, setValidation] = useState("")
  const mutation = useMutation({
    mutationFn: () => saveReviewPolicies(schema.parse(values)),
    onSuccess: async (data) => {
      setValues(data)
      changes.markSaved(data)
      toast.success("Verification settings saved.")
      await refresh()
    },
  })
  const changes = useFormChanges(values, (next) => {
    setValues(next)
    mutation.reset()
    setValidation("")
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    if (!canEdit || mutation.isPending || !changes.dirty) return
    const result = schema.safeParse(values)
    if (!result.success) {
      setValidation("Choose a valid reviewer for both skills and achievements.")
      return
    }
    setValidation("")
    mutation.mutate()
  }
  const conflict =
    mutation.error instanceof ApiError && mutation.error.status === 409
  const disabled = !canEdit || mutation.isPending
  function update(
    kind: ReviewPolicies["policies"][number]["kind"],
    next: Partial<ReviewPolicies["policies"][number]>
  ) {
    setValues((v) => ({
      policies: v.policies.map((p) =>
        p.kind === kind ? { ...p, ...next } : p
      ),
    }))
  }
  return (
    <>
      <form noValidate className="space-y-6" onSubmit={submit}>
        {(["SKILL", "ACHIEVEMENT"] as const).map((kind) => {
          const policy = values.policies.find((p) => p.kind === kind)!
          const id = kind.toLowerCase()
          const skill = kind === "SKILL"
          return (
            <SettingsSection
              key={kind}
              title={skill ? "Skills" : "Achievements"}
              icon={skill ? BadgeCheck : Trophy}
              description={
                skill
                  ? "Skills people add to their profile, with supporting evidence."
                  : "Awards, training and other achievements people add to their profile."
              }
            >
              <SettingSwitch
                id={`${id}-verification`}
                label="Require verification"
                description={
                  policy.verification_required
                    ? "Entries appear on profiles only after a reviewer approves them."
                    : "Entries appear on profiles immediately and are marked as not reviewed."
                }
                checked={policy.verification_required}
                disabled={disabled}
                onCheckedChange={(verification_required) =>
                  update(kind, { verification_required })
                }
              />
              {policy.verification_required && (
                <SettingSelect
                  id={`${id}-reviewer`}
                  label="Send verification requests to"
                  description={
                    destinations.find(
                      (d) => d.value === policy.review_destination
                    )?.description
                  }
                  value={policy.review_destination}
                  options={destinations}
                  disabled={disabled}
                  onChange={(review_destination) =>
                    update(kind, { review_destination })
                  }
                />
              )}
            </SettingsSection>
          )
        })}
        <SettingsNotice>
          <h2 className="font-medium">How changes apply</h2>
          <ul className="list-disc space-y-1 pl-4 text-muted-foreground">
            <li>
              Changes affect new submissions and resubmissions. Existing
              submissions keep their original rules, and approved entries stay
              on profiles.
            </li>
            <li>
              When verification is required, administrators review entries from
              coordinators and coordinator applicants. Nobody can review their
              own.
            </li>
            <li>
              Evidence is still required when verification is turned off, and
              achievement limits still apply.
            </li>
          </ul>
        </SettingsNotice>
        {(validation || mutation.error) && (
          <SettingsError
            message={validation || managementError(mutation.error)}
            onReload={conflict ? () => setReloading(true) : undefined}
          />
        )}
        {canEdit && (
          <FormActions
            changes={changes}
            pending={mutation.isPending}
            submitLabel="Save settings"
          />
        )}
      </form>
      {reloading && (
        <ReviewConfirmation
          title="Reload latest settings?"
          description="Your unsaved changes will be discarded."
          confirmLabel="Reload settings"
          withComment={false}
          pending={mutation.isPending}
          onCancel={() => setReloading(false)}
          onConfirm={onReload}
        />
      )}
    </>
  )
}
