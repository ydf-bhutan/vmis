"use client"

import { useState, type FormEvent } from "react"
import { useRouter } from "next/navigation"
import { useMutation } from "@tanstack/react-query"
import { BadgeCheck, Settings2, Trophy } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { Switch } from "@/components/ui/switch"
import { Label } from "@/components/ui/label"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import {
  QueryState,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { formatDate, managementError } from "@/features/management/lib/workflow"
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
      "Notify the primary Organization / Institution coordinator first, then a Dzongkhag coordinator if available. Administrators handle requests when no coordinator is available.",
  },
  {
    value: "ORGANIZATION_COORDINATOR",
    label: "Organization / Institution coordinator",
    description:
      "Send requests to coordinators assigned to the member's primary active Organization / Institution. If none are available, send them to administrators.",
  },
  {
    value: "AREA_COORDINATOR",
    label: "Dzongkhag coordinator",
    description:
      "Notify the coordinator for the primary Organization / Institution's area, or the member's current-address area if no Organization / Institution area is available. Administrators handle requests when no coordinator is available.",
  },
  {
    value: "ADMIN",
    label: "Administrator",
    description:
      "Administrators review these submissions. Coordinators will not receive the requests or access their evidence.",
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
  const query = useReviewPolicies(true),
    [generation, setGeneration] = useState(0)
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <QueryState
        loading={query.isPending}
        error={query.data ? undefined : query.error}
        retry={() => void query.refetch()}
      >
        {query.data && (
          <PolicyEditor
            key={generation}
            initial={query.data}
            onReload={async () => {
              const result = await query.refetch()
              if (result.error) throw result.error
              if (result.data) setGeneration((g) => g + 1)
            }}
          />
        )}
      </QueryState>
    </main>
  )
}
function PolicyEditor({
  initial,
  onReload,
}: {
  initial: ReviewPolicies
  onReload: () => Promise<void>
}) {
  const router = useRouter(),
    access = usePermissions(),
    refresh = useRefreshEvidence()
  const [values, setValues] = useState(initial),
    [reloading, setReloading] = useState(false),
    [validation, setValidation] = useState("")
  const canEdit = access.can("portfolio_records.settings.update")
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
  return (
    <CatalogEditorSection
      title="Skills & achievement verification"
      icon={Settings2}
      description="Choose when skills and achievements need verification and who reviews them."
      onClose={() => router.push("/dashboard")}
      pending={mutation.isPending}
    >
      <form noValidate className="space-y-6" onSubmit={submit}>
        {(["SKILL", "ACHIEVEMENT"] as const).map((kind) => {
          const policy = values.policies.find((p) => p.kind === kind)!,
            id = kind.toLowerCase(),
            Icon = kind === "SKILL" ? BadgeCheck : Trophy
          const disabled = !canEdit || mutation.isPending
          return (
            <section
              key={kind}
              className="space-y-4 border-b pb-7"
              aria-labelledby={`${id}-heading`}
            >
              <div className="flex items-center gap-2">
                <Icon
                  className="size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <h2 id={`${id}-heading`} className="text-base font-semibold">
                  {kind === "SKILL" ? "Skills" : "Achievements"}
                </h2>
              </div>
              <div className="flex items-start justify-between gap-5 rounded-xl border bg-card p-4 sm:p-5">
                <div className="space-y-1">
                  <Label htmlFor={`${id}-verification`}>
                    Require verification
                  </Label>
                  <p
                    id={`${id}-help`}
                    className="text-sm leading-6 text-muted-foreground"
                  >
                    {policy.verification_required
                      ? "Entries appear on profiles only after a reviewer approves them."
                      : "Entries appear on profiles immediately and are marked as not reviewed."}
                  </p>
                </div>
                <Switch
                  id={`${id}-verification`}
                  aria-describedby={`${id}-help`}
                  checked={policy.verification_required}
                  disabled={disabled}
                  onCheckedChange={(verification_required) =>
                    setValues((v) => ({
                      policies: v.policies.map((p) =>
                        p.kind === kind ? { ...p, verification_required } : p
                      ),
                    }))
                  }
                />
              </div>
              {policy.verification_required && (
                <div className="rounded-xl border bg-card p-4 sm:p-5">
                  <RegistrationField
                    name={`${id}-reviewer`}
                    label="Send verification requests to"
                    value={policy.review_destination}
                    onChange={(_, destination) =>
                      setValues((v) => ({
                        policies: v.policies.map((p) =>
                          p.kind === kind
                            ? {
                                ...p,
                                review_destination:
                                  destination as ReviewDestination,
                              }
                            : p
                        ),
                      }))
                    }
                    options={destinations}
                    description={
                      destinations.find(
                        (d) => d.value === policy.review_destination
                      )?.description
                    }
                    disabled={disabled}
                    required
                  />
                </div>
              )}
            </section>
          )
        })}
        <section className="space-y-2 text-sm leading-6">
          <h2 className="font-semibold">How these settings apply</h2>
          <p className="text-muted-foreground">
            Changes apply to new submissions and resubmissions. Existing
            submissions keep their original rules; approved entries stay on
            profiles.
          </p>
          <p className="text-muted-foreground">
            When verification is required, coordinators and coordinator
            applicants are reviewed by administrators. Nobody can review their
            own submission. Evidence and achievement limits are required in both
            modes.
          </p>
        </section>
        {!canEdit && (
          <p className="text-sm text-muted-foreground">
            You have view-only access to these settings.
          </p>
        )}
        {(validation || mutation.error) && (
          <div role="alert" className="space-y-2 text-sm text-destructive">
            <p>{validation || managementError(mutation.error)}</p>
            {conflict && (
              <Button
                type="button"
                variant="outline"
                onClick={() => setReloading(true)}
              >
                Reload latest settings
              </Button>
            )}
          </div>
        )}
        {values.policies.some((p) => p.updated_at) && (
          <p className="text-xs text-muted-foreground">
            Last updated{" "}
            {formatDate(
              values.policies
                .map((p) => p.updated_at ?? "")
                .sort()
                .at(-1)
            )}
          </p>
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
    </CatalogEditorSection>
  )
}
