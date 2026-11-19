"use client"

import { useState, useRef } from "react"
import { useRouter } from "next/navigation"
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { Settings2 } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import {
  Choice,
  QueryState,
} from "@/features/locations/components/management-controls"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { managementError } from "@/features/management/lib/workflow"
import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

const schema = z.object({
  version: z.number().int().min(0),
  review_destination: z.enum(["COORDINATOR", "ADMIN"]),
  membership_requires_verification: z.boolean(),
  consent_policy: z.enum(["ALL", "UNDER_AGE", "NONE"]),
  consent_age_threshold: z.number().int().min(1).max(100),
  allow_manual_coordinator_assignment: z.boolean(),
})
type Policy = z.infer<typeof schema> & { updated_at?: string | null }
const endpoint = "/api/v1/admin/onboarding-settings"

export function OnboardingSettingsPage() {
  const user = useCurrentUser()
  const router = useRouter()
  const query = useQuery({
    queryKey: ["onboarding-settings", user.data?.id],
    enabled: Boolean(user.data?.id),
    queryFn: async ({ signal }) =>
      (await request<ApiResponse<Policy>>(endpoint, { signal })).data,
    retry: false,
    refetchOnWindowFocus: false,
  })
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        title="Onboarding settings"
        icon={Settings2}
        description="Manage coordinator assignments, membership reviews and guardian consent."
        onClose={() => router.push("/dashboard")}
      >
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        >
          {query.data && <PolicyEditor initial={query.data} />}
        </QueryState>
      </CatalogEditorSection>
    </main>
  )
}

function PolicyEditor({ initial }: { initial: Policy }) {
  const access = usePermissions()
  const client = useQueryClient()
  const [values, setValues] = useState(initial)
  const [error, setError] = useState("")
  const lock = useRef(false)
  const mutation = useMutation({
    mutationFn: async (payload: z.infer<typeof schema>) =>
      (
        await request<ApiResponse<Policy>>(endpoint, {
          method: "PUT",
          body: JSON.stringify(payload),
        })
      ).data,
    onSuccess: async (data) => {
      setValues(data)
      toast.success("Onboarding settings saved.")
      await Promise.all([
        client.invalidateQueries({ queryKey: ["registration"] }),
        client.invalidateQueries({ queryKey: ["management"] }),
        client.invalidateQueries({ queryKey: ["users"] }),
        client.invalidateQueries({ queryKey: ["onboarding"] }),
      ])
    },
  })
  const canEdit = access.can("onboarding.settings.update")
  return (
    <form
      className="space-y-7"
      onSubmit={async (event) => {
        event.preventDefault()
        if (!canEdit || lock.current) return
        const parsed = schema.safeParse(values)
        if (!parsed.success) {
          setError("Choose valid settings and an age from 1 to 100.")
          return
        }
        lock.current = true
        setError("")
        try {
          await mutation.mutateAsync(parsed.data)
        } catch (cause) {
          setError(managementError(cause))
        } finally {
          lock.current = false
        }
      }}
    >
      <fieldset
        disabled={!canEdit || mutation.isPending}
        className="min-w-0 space-y-7 disabled:opacity-60"
      >
        <section className="space-y-5">
          <h2 className="text-base font-semibold">Coordinator assignments</h2>
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-1">
              <Label htmlFor="manual-coordinators">
                Allow manual coordinator assignments
              </Label>
              <p
                id="manual-coordinators-help"
                className="text-sm text-muted-foreground"
              >
                Authorized administrators can assign or replace coordinators
                directly.
              </p>
            </div>
            <Switch
              id="manual-coordinators"
              aria-describedby="manual-coordinators-help"
              checked={values.allow_manual_coordinator_assignment}
              onCheckedChange={(checked) =>
                setValues({
                  ...values,
                  allow_manual_coordinator_assignment: checked,
                })
              }
            />
          </div>
        </section>
        <section className="space-y-4 border-t pt-6">
          <h2 className="text-base font-semibold">Review routing</h2>
          <Choice
            label="Send membership and consent reviews to"
            value={values.review_destination}
            onChange={(value) =>
              setValues({
                ...values,
                review_destination: value as Policy["review_destination"],
              })
            }
            options={[
              {
                value: "COORDINATOR",
                label: "Organization / Institution's cluster coordinator",
              },
              { value: "ADMIN", label: "Administrators" },
            ]}
          />
          <p className="text-sm text-muted-foreground">
            Coordinator routing uses a current assignment to the requested
            organization. When no eligible coordinator is available,
            administrators are notified. Administrators retain oversight in
            either mode.
          </p>
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-1">
              <Label htmlFor="membership-verification">
                Require membership approval
              </Label>
              <p
                id="membership-verification-help"
                className="text-sm text-muted-foreground"
              >
                When disabled, new affiliations become active immediately.
                Existing requests and decisions are retained.
              </p>
            </div>
            <Switch
              id="membership-verification"
              aria-describedby="membership-verification-help"
              checked={values.membership_requires_verification}
              onCheckedChange={(checked) =>
                setValues({
                  ...values,
                  membership_requires_verification: checked,
                })
              }
            />
          </div>
        </section>
        <section className="space-y-4 border-t pt-6">
          <h2 className="text-base font-semibold">Guardian consent</h2>
          <Choice
            label="Consent requirement"
            value={values.consent_policy}
            onChange={(value) =>
              setValues({
                ...values,
                consent_policy: value as Policy["consent_policy"],
              })
            }
            options={[
              { value: "ALL", label: "Required for all volunteers" },
              {
                value: "UNDER_AGE",
                label: "Required below the configured age",
              },
              { value: "NONE", label: "Not required" },
            ]}
          />
          {values.consent_policy === "UNDER_AGE" && (
            <div className="max-w-xs space-y-2">
              <Label htmlFor="consent-age">Consent required below age</Label>
              <Input
                id="consent-age"
                type="number"
                min={1}
                max={100}
                step={1}
                required
                value={
                  Number.isNaN(values.consent_age_threshold)
                    ? ""
                    : values.consent_age_threshold
                }
                onChange={(event) =>
                  setValues({
                    ...values,
                    consent_age_threshold: event.target.valueAsNumber,
                  })
                }
              />
            </div>
          )}
          <p className="text-sm text-muted-foreground">
            Consent follows the same review destination as memberships.
            Membership acceptance does not automatically verify consent.
            Eligibility always checks the current requirement.
          </p>
        </section>
      </fieldset>
      <p className="text-sm text-muted-foreground">
        Routing changes apply to access for current requests as well as new
        submissions. Previously delivered notifications may still be visible;
        opening them checks the current scope.
      </p>
      {error && (
        <div role="alert" className="space-y-2 text-sm text-destructive">
          <p>{error}</p>
          <Button
            type="button"
            variant="outline"
            onClick={() => window.location.reload()}
          >
            Reload current settings
          </Button>
        </div>
      )}
      {canEdit && (
        <div className="flex justify-end">
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving…" : "Save settings"}
          </Button>
        </div>
      )}
    </form>
  )
}
