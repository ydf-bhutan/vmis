"use client"

import { useState, useRef } from "react"
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import {
  Building2,
  ClipboardCheck,
  HeartHandshake,
  ShieldCheck,
  UserRoundCog,
  UserRoundPlus,
} from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import {
  settingHelpId,
  SettingOptions,
  SettingRow,
  SettingSwitch,
  SettingsError,
  SettingsNote,
  SettingsPage,
  SettingsSection,
  SettingsTab,
  SettingsTabs,
  UnitInput,
} from "@/components/settings"
import { QueryState } from "@/features/management/components/workflow-ui"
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
  allow_public_registration: z.boolean(),
  allow_independent_volunteers: z.boolean(),
  require_verified_email_for_applications: z.boolean(),
  area_can_review_organizations: z.boolean(),
  consent_fallback: z.enum(["ADMIN", "ADMIN_AND_AREA"]),
})
type Policy = z.infer<typeof schema> & { updated_at?: string | null }
const endpoint = "/api/v1/admin/onboarding-settings"

const tabs = [
  { value: "joining", label: "Joining" },
  { value: "reviews", label: "Reviews" },
  { value: "coordinators", label: "Coordinators" },
]

export function OnboardingSettingsPage() {
  const user = useCurrentUser()
  const canEdit = usePermissions().can("onboarding.settings.update")
  const query = useQuery({
    queryKey: ["onboarding-settings", user.data?.id],
    enabled: Boolean(user.data?.id),
    queryFn: async ({ signal }) =>
      (await request<ApiResponse<Policy>>(endpoint, { signal })).data,
    retry: false,
    refetchOnWindowFocus: false,
  })
  return (
    <SettingsPage
      title="Onboarding settings"
      icon={UserRoundPlus}
      description="Decide who can join VMIS, what volunteers need before they take part, and who reviews their requests."
      viewOnly={Boolean(query.data) && !canEdit}
    >
      <SettingsTabs label="Onboarding settings" tabs={tabs}>
        <QueryState
          loading={query.isPending}
          error={query.data ? undefined : query.error}
          retry={() => void query.refetch()}
        >
          {query.data && (
            <PolicyEditor initial={query.data} canEdit={canEdit} />
          )}
        </QueryState>
      </SettingsTabs>
    </SettingsPage>
  )
}

function PolicyEditor({
  initial,
  canEdit,
}: {
  initial: Policy
  canEdit: boolean
}) {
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
      changes.markSaved(data)
      toast.success("Onboarding settings saved.")
      await Promise.all([
        client.invalidateQueries({ queryKey: ["registration"] }),
        client.invalidateQueries({ queryKey: ["management"] }),
        client.invalidateQueries({ queryKey: ["users"] }),
        client.invalidateQueries({ queryKey: ["onboarding"] }),
        client.invalidateQueries({ queryKey: ["onboarding-settings"] }),
      ])
    },
  })
  const changes = useFormChanges(values, (next) => {
    setValues(next)
    setError("")
  })
  const disabled = !canEdit || mutation.isPending
  function update(next: Partial<Policy>) {
    setValues((current) => ({ ...current, ...next }))
  }
  return (
    <form
      className="space-y-6"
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
      <SettingsTab value="joining">
        <SettingsSection
          title="Sign-ups"
          icon={UserRoundPlus}
          description="Control whether visitors can create their own accounts."
        >
          <SettingSwitch
            id="public-registration"
            label="Allow new sign-ups"
            description={
              values.allow_public_registration
                ? "Anyone can create an account from the sign-up page."
                : "Only people you invite can join. Existing users can still log in."
            }
            checked={values.allow_public_registration}
            disabled={disabled}
            onCheckedChange={(allow_public_registration) =>
              update({ allow_public_registration })
            }
          />
        </SettingsSection>

        <SettingsSection
          title="Volunteer requirements"
          icon={HeartHandshake}
          description="What a volunteer needs before they can take part in events."
        >
          <SettingSwitch
            id="independent-volunteers"
            label="Allow independent volunteers"
            description={
              values.allow_independent_volunteers
                ? "Volunteers can take part without belonging to an Organization / Institution. All other requirements still apply."
                : "Volunteers need an active Organization / Institution membership to take part."
            }
            checked={values.allow_independent_volunteers}
            disabled={disabled}
            onCheckedChange={(allow_independent_volunteers) =>
              update({ allow_independent_volunteers })
            }
          />
        </SettingsSection>

        <SettingsSection
          title="Guardian consent"
          icon={ShieldCheck}
          description="Who must submit a signed form from a parent or guardian before taking part."
        >
          <SettingOptions
            id="consent-policy"
            label="Consent requirement"
            value={values.consent_policy}
            disabled={disabled}
            onChange={(consent_policy) => update({ consent_policy })}
            options={[
              {
                value: "ALL",
                label: "Everyone",
                description:
                  "All participants need consent, whatever their age.",
              },
              {
                value: "UNDER_AGE",
                label: "Below a set age",
                description:
                  "Only participants younger than the age you choose.",
              },
              {
                value: "NONE",
                label: "Not required",
                description: "Nobody needs to submit a consent form.",
              },
            ]}
          />
          {values.consent_policy === "UNDER_AGE" && (
            <SettingRow
              id="consent-age"
              label="Consent required below age"
              description="Participants need consent until they reach this age."
            >
              <UnitInput
                id="consent-age"
                type="number"
                inputMode="numeric"
                unit="years"
                min={1}
                max={100}
                step={1}
                required
                disabled={disabled}
                aria-describedby={settingHelpId("consent-age")}
                value={
                  Number.isNaN(values.consent_age_threshold)
                    ? ""
                    : values.consent_age_threshold
                }
                onChange={(event) =>
                  update({ consent_age_threshold: event.target.valueAsNumber })
                }
              />
            </SettingRow>
          )}
          <SettingsNote>
            <p>
              A change applies to everyone straight away, including people who
              already joined. Approving a membership does not approve consent.
            </p>
          </SettingsNote>
        </SettingsSection>
      </SettingsTab>

      <SettingsTab value="reviews">
        <SettingsSection
          title="Membership and consent reviews"
          icon={ClipboardCheck}
          description="Requests to join an Organization / Institution, and guardian consent forms."
        >
          <SettingSwitch
            id="membership-verification"
            label="Require membership approval"
            description={
              values.membership_requires_verification
                ? "A reviewer must approve each request to join an Organization / Institution."
                : "New memberships become active immediately. Existing requests and decisions are kept."
            }
            checked={values.membership_requires_verification}
            disabled={disabled}
            onCheckedChange={(membership_requires_verification) =>
              update({ membership_requires_verification })
            }
          />
          <SettingOptions
            id="review-destination"
            label="Send membership and consent reviews to"
            value={values.review_destination}
            disabled={disabled}
            onChange={(review_destination) => update({ review_destination })}
            options={[
              {
                value: "COORDINATOR",
                label: "Cluster coordinators",
                description:
                  "The coordinator currently assigned to the Organization / Institution. Administrators can still see and review everything.",
              },
              {
                value: "ADMIN",
                label: "Administrators",
                description: "Only administrators review these requests.",
              },
            ]}
          />
          {values.review_destination === "COORDINATOR" && (
            <SettingOptions
              id="consent-fallback"
              label="Guardian consent fallback reviewer"
              description="Who reviews consent when the volunteer has no available cluster coordinator."
              value={values.consent_fallback}
              disabled={disabled}
              onChange={(consent_fallback) => update({ consent_fallback })}
              options={[
                {
                  value: "ADMIN",
                  label: "Administrators",
                  description: "Only administrators step in.",
                },
                {
                  value: "ADMIN_AND_AREA",
                  label: "Administrators and Dzongkhag coordinators",
                  description:
                    "The Dzongkhag coordinator for that area can review it too.",
                },
              ]}
            />
          )}
          <SettingsNote>
            <p>
              Changing the reviewer also moves requests that are already
              waiting.
            </p>
          </SettingsNote>
        </SettingsSection>

        <SettingsSection
          title="Organization / Institution requests"
          icon={Building2}
          description="Requests to add a new Organization / Institution to VMIS."
        >
          <SettingSwitch
            id="area-organization-reviews"
            label="Allow Dzongkhag coordinators to review Organization / Institution requests"
            description="They can review requests from their assigned Dzongkhags if their role includes that permission."
            checked={values.area_can_review_organizations}
            disabled={disabled}
            onCheckedChange={(area_can_review_organizations) =>
              update({ area_can_review_organizations })
            }
          />
        </SettingsSection>
      </SettingsTab>

      <SettingsTab value="coordinators">
        <SettingsSection
          title="Coordinators"
          icon={UserRoundCog}
          description="How people become cluster and Dzongkhag coordinators."
        >
          <SettingSwitch
            id="verified-application-email"
            label="Require verified email"
            description="People must verify their email address before they can apply to be a coordinator."
            checked={values.require_verified_email_for_applications}
            disabled={disabled}
            onCheckedChange={(require_verified_email_for_applications) =>
              update({ require_verified_email_for_applications })
            }
          />
          <SettingSwitch
            id="manual-coordinators"
            label="Allow manual coordinator assignments"
            description="Authorized administrators can assign or replace a coordinator directly, without an application."
            checked={values.allow_manual_coordinator_assignment}
            disabled={disabled}
            onCheckedChange={(allow_manual_coordinator_assignment) =>
              update({ allow_manual_coordinator_assignment })
            }
          />
        </SettingsSection>
      </SettingsTab>

      {error && (
        <SettingsError
          message={error}
          onReload={() => window.location.reload()}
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
  )
}
