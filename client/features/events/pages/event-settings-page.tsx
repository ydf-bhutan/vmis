"use client"

import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Award, CalendarClock, CalendarCog, Lock } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import {
  settingHelpId,
  SettingRow,
  SettingSwitch,
  SettingsError,
  SettingsNote,
  SettingsPage,
  SettingsSection,
  UnitInput,
} from "@/components/settings"
import {
  eventKeys,
  getEventSettings,
  saveEventSettings,
  type EventSettings,
} from "@/features/events/api/events-api"
import {
  QueryState,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import { managementError } from "@/features/management/lib/workflow"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { userQueryKeys } from "@/features/users/api/query-keys"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"

const MIN_FINALIZE_DAYS = 1
const MAX_FINALIZE_DAYS = 90

const schema = z.object({
  minimum_gap_minutes: z.number().int().min(0).max(1440),
  auto_finalize_enabled: z.boolean(),
  admins_earn_service_hours: z.boolean(),
  auto_finalize_after_days: z
    .number()
    .int()
    .min(MIN_FINALIZE_DAYS)
    .max(MAX_FINALIZE_DAYS),
  version: z.number().int().min(0),
})

type FormValues = {
  minimum_gap_minutes: string
  auto_finalize_enabled: boolean
  admins_earn_service_hours: boolean
  // Kept as text so a half-typed number is not replaced while editing.
  auto_finalize_after_days: string
  version: number
}

function toForm(settings: EventSettings): FormValues {
  return {
    auto_finalize_enabled: settings.auto_finalize_enabled,
    admins_earn_service_hours: settings.admins_earn_service_hours ?? false,
    auto_finalize_after_days: String(settings.auto_finalize_after_days),
    minimum_gap_minutes: String(settings.minimum_gap_minutes ?? 60),
    version: settings.version,
  }
}

export function EventSettingsPage() {
  return (
    <PermissionGate permissions="events.settings.read">
      <SettingsContent />
    </PermissionGate>
  )
}

function SettingsContent() {
  const currentUser = useCurrentUser()
  const userId = currentUser.data?.id
  const query = useQuery({
    queryKey: eventKeys.settings(userId ?? ""),
    queryFn: ({ signal }) => getEventSettings(signal),
    enabled: Boolean(userId),
  })
  const [generation, setGeneration] = useState(0)
  const canEdit = usePermissions().can("events.settings.update")
  return (
    <SettingsPage
      title="Event settings"
      icon={CalendarCog}
      description="Set how far apart events must be, whether administrators earn service hours, and when the records of a completed event are locked."
      viewOnly={Boolean(query.data) && !canEdit}
    >
      <QueryState
        loading={query.isPending}
        error={query.data ? undefined : query.error}
        retry={() => void query.refetch()}
      >
        {query.data && userId && (
          <SettingsEditor
            key={generation}
            initial={query.data}
            userId={userId}
            canEdit={canEdit}
            onReload={async () => {
              const result = await query.refetch()
              if (result.error) throw result.error
              if (result.data) setGeneration((value) => value + 1)
            }}
          />
        )}
      </QueryState>
    </SettingsPage>
  )
}

function SettingsEditor({
  initial,
  userId,
  canEdit,
  onReload,
}: {
  initial: EventSettings
  userId: string
  canEdit: boolean
  onReload: () => Promise<void>
}) {
  const queryClient = useQueryClient()
  const [values, setValues] = useState(() => toForm(initial))
  const [reloading, setReloading] = useState(false)
  const [validation, setValidation] = useState<{
    field: "minimum_gap_minutes" | "auto_finalize_after_days"
    message: string
  } | null>(null)

  const mutation = useMutation({
    mutationFn: (settings: z.infer<typeof schema>) =>
      saveEventSettings(settings),
    onSuccess: (saved) => {
      const next = toForm(saved)
      setValues(next)
      changes.markSaved(next)
      queryClient.setQueryData(eventKeys.settings(userId), saved)
      toast.success("Event settings saved.")
      // Hours, badges and the Service Progress link depend on these settings.
      void queryClient.invalidateQueries({ queryKey: userQueryKeys.current() })
      void queryClient.invalidateQueries({ queryKey: ["service-hours"] })
    },
  })

  const changes = useFormChanges(values, (next) => {
    setValues(next)
    mutation.reset()
    setValidation(null)
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!canEdit || mutation.isPending || !changes.dirty) return
    const days = values.auto_finalize_after_days.trim()
    const gap = values.minimum_gap_minutes.trim()
    const result = schema.safeParse({
      ...values,
      minimum_gap_minutes: /^\d+$/.test(gap) ? Number(gap) : Number.NaN,
      auto_finalize_after_days: /^\d+$/.test(days) ? Number(days) : Number.NaN,
    })
    if (!result.success) {
      const gapInvalid =
        result.error.issues[0]?.path[0] === "minimum_gap_minutes"
      setValidation(
        gapInvalid
          ? {
              field: "minimum_gap_minutes",
              message: "Enter a whole number of minutes from 0 to 1,440.",
            }
          : {
              field: "auto_finalize_after_days",
              message: `Enter a whole number of days from ${MIN_FINALIZE_DAYS} to ${MAX_FINALIZE_DAYS}.`,
            }
      )
      return
    }
    setValidation(null)
    mutation.mutate(result.data)
  }

  const conflict =
    mutation.error instanceof ApiError && mutation.error.status === 409
  const disabled = !canEdit || mutation.isPending
  const gapError =
    validation?.field === "minimum_gap_minutes" ? validation.message : undefined
  const daysError =
    validation?.field === "auto_finalize_after_days"
      ? validation.message
      : undefined

  return (
    <>
      <form noValidate className="space-y-6" onSubmit={submit}>
        <SettingsSection
          title="Scheduling"
          icon={CalendarClock}
          description="Give people enough time to get from one event to the next."
        >
          <SettingRow
            id="minimum-gap"
            label="Minimum time between events"
            description="The shortest break a volunteer or coordinator must have between two events on the same day in Bhutan. Enter 0 to allow back-to-back events."
            error={gapError}
          >
            <UnitInput
              id="minimum-gap"
              type="number"
              inputMode="numeric"
              unit="minutes"
              min={0}
              max={1440}
              step={1}
              value={values.minimum_gap_minutes}
              disabled={disabled}
              aria-describedby={settingHelpId("minimum-gap")}
              aria-invalid={Boolean(gapError) || undefined}
              onChange={(event) =>
                setValues((current) => ({
                  ...current,
                  minimum_gap_minutes: event.target.value,
                }))
              }
            />
          </SettingRow>
          <SettingsNote>
            <p>Events that overlap are always blocked.</p>
          </SettingsNote>
        </SettingsSection>
        <SettingsSection
          title="Service hours and badges"
          icon={Award}
          description="Volunteers and coordinators always earn these. Choose whether administrators do too."
        >
          <SettingSwitch
            id="admins-earn-hours"
            label="Administrators earn service hours and badges"
            description={
              values.admins_earn_service_hours
                ? "Administrators earn hours and badges for events they join or create, like everyone else."
                : "Administrators can still join events and receive event certificates, but earn no hours or badges."
            }
            checked={values.admins_earn_service_hours}
            disabled={disabled}
            onCheckedChange={(admins_earn_service_hours) =>
              setValues((current) => ({
                ...current,
                admins_earn_service_hours,
              }))
            }
          />
          <SettingsNote>
            <p>
              Nothing is deleted. Turning this off hides hours and badges earned
              as an administrator and leaves them out of reports. Turning it on
              brings them back.
            </p>
            <p>
              Hours earned before someone became an administrator always count.
            </p>
          </SettingsNote>
        </SettingsSection>
        <SettingsSection
          title="Finalizing records"
          icon={Lock}
          description="Finalizing locks an event's attendance and service hours so they can no longer be changed."
        >
          <SettingSwitch
            id="auto-finalize"
            label="Finalize automatically"
            description={
              values.auto_finalize_enabled
                ? "Completed events are finalized after the waiting period below."
                : "Records stay open until an organiser finalizes them."
            }
            checked={values.auto_finalize_enabled}
            disabled={disabled}
            onCheckedChange={(auto_finalize_enabled) =>
              setValues((current) => ({ ...current, auto_finalize_enabled }))
            }
          />
          {values.auto_finalize_enabled && (
            <SettingRow
              id="auto-finalize-days"
              label="Days after the event ends"
              description={`How long coordinators have to correct attendance before it is locked. Choose from ${MIN_FINALIZE_DAYS} to ${MAX_FINALIZE_DAYS} days.`}
              error={daysError}
            >
              <UnitInput
                id="auto-finalize-days"
                type="number"
                inputMode="numeric"
                unit="days"
                min={MIN_FINALIZE_DAYS}
                max={MAX_FINALIZE_DAYS}
                step={1}
                value={values.auto_finalize_after_days}
                disabled={disabled}
                aria-describedby={settingHelpId("auto-finalize-days")}
                aria-invalid={Boolean(daysError) || undefined}
                onChange={(event) =>
                  setValues((current) => ({
                    ...current,
                    auto_finalize_after_days: event.target.value,
                  }))
                }
              />
            </SettingRow>
          )}
          <SettingsNote>
            <p>
              After finalizing, the event report can still be submitted, and
              certificates can still be requested and issued.
            </p>
            <p>
              Events with attendance that still needs review are never finalized
              automatically. Organisers can also finalize a completed event
              earlier from the events list.
            </p>
          </SettingsNote>
        </SettingsSection>
        {mutation.error && (
          <SettingsError
            message={managementError(mutation.error)}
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
