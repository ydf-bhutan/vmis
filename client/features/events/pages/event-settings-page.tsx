"use client"

import { useEffect, useState, type FormEvent } from "react"
import { useRouter } from "next/navigation"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Lock, Settings2 } from "lucide-react"
import { toast } from "sonner"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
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
import { formatDate, managementError } from "@/features/management/lib/workflow"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"

const MIN_FINALIZE_DAYS = 1
const MAX_FINALIZE_DAYS = 90

const schema = z.object({
  minimum_gap_minutes: z.number().int().min(0).max(1440),
  auto_finalize_enabled: z.boolean(),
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
  // Kept as text so a half-typed number is not replaced while editing.
  auto_finalize_after_days: string
  version: number
}

function toForm(settings: EventSettings): FormValues {
  return {
    auto_finalize_enabled: settings.auto_finalize_enabled,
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
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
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
            onReload={async () => {
              const result = await query.refetch()
              if (result.error) throw result.error
              if (result.data) setGeneration((value) => value + 1)
            }}
          />
        )}
      </QueryState>
    </main>
  )
}

function SettingsEditor({
  initial,
  userId,
  onReload,
}: {
  initial: EventSettings
  userId: string
  onReload: () => Promise<void>
}) {
  const router = useRouter()
  const access = usePermissions()
  const queryClient = useQueryClient()
  const [values, setValues] = useState(() => toForm(initial))
  const [baseline, setBaseline] = useState(() => toForm(initial))
  const [updatedAt, setUpdatedAt] = useState(initial.updated_at)
  const [confirmation, setConfirmation] = useState<"reload" | "leave" | null>(
    null
  )
  const [validation, setValidation] = useState("")
  const dirty = JSON.stringify(values) !== JSON.stringify(baseline)
  const canEdit = access.can("events.settings.update")

  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = ""
    }
    window.addEventListener("beforeunload", warn)
    return () => window.removeEventListener("beforeunload", warn)
  }, [dirty])

  const mutation = useMutation({
    mutationFn: (settings: z.infer<typeof schema>) =>
      saveEventSettings(settings),
    onSuccess: (saved) => {
      const next = toForm(saved)
      setValues(next)
      setBaseline(next)
      setUpdatedAt(saved.updated_at)
      queryClient.setQueryData(eventKeys.settings(userId), saved)
      toast.success("Event settings saved.")
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!canEdit || mutation.isPending || !dirty) return
    const days = values.auto_finalize_after_days.trim()
    const gap = values.minimum_gap_minutes.trim()
    const result = schema.safeParse({
      ...values,
      minimum_gap_minutes: /^\d+$/.test(gap) ? Number(gap) : Number.NaN,
      auto_finalize_after_days: /^\d+$/.test(days) ? Number(days) : Number.NaN,
    })
    if (!result.success) {
      setValidation(
        result.error.issues[0]?.path[0] === "minimum_gap_minutes"
          ? "Enter a whole number of minutes from 0 to 1,440."
          : `Enter a whole number of days from ${MIN_FINALIZE_DAYS} to ${MAX_FINALIZE_DAYS}.`
      )
      return
    }
    setValidation("")
    mutation.mutate(result.data)
  }

  const conflict =
    mutation.error instanceof ApiError && mutation.error.status === 409
  const disabled = !canEdit || mutation.isPending
  const errorMessage =
    validation || (mutation.error ? managementError(mutation.error) : "")

  return (
    <CatalogEditorSection
      title="Event settings"
      icon={Settings2}
      description="Set scheduling rules and choose when to finalize completed events."
      onClose={() =>
        dirty ? setConfirmation("leave") : router.push("/dashboard")
      }
      pending={mutation.isPending}
    >
      <form noValidate className="space-y-6" onSubmit={submit}>
        <section className="space-y-2 border-b pb-6">
          <Label htmlFor="minimum-gap">
            Minimum time between events (minutes)
          </Label>
          <Input
            id="minimum-gap"
            className="max-w-40"
            type="number"
            min={0}
            max={1440}
            step={1}
            value={values.minimum_gap_minutes}
            disabled={disabled}
            aria-describedby="minimum-gap-help"
            onChange={(event) =>
              setValues((current) => ({
                ...current,
                minimum_gap_minutes: event.target.value,
              }))
            }
          />
          <p id="minimum-gap-help" className="text-sm text-muted-foreground">
            Applies to volunteers and coordinators on the same day in Bhutan.
            Enter 0 to allow back-to-back events. Overlapping events are always
            blocked.
          </p>
        </section>
        <section
          className="space-y-4 border-b pb-7"
          aria-labelledby="finalize-heading"
        >
          <div className="flex items-center gap-2">
            <Lock className="size-4 text-muted-foreground" aria-hidden="true" />
            <h2 id="finalize-heading" className="text-base font-semibold">
              Finalizing records
            </h2>
          </div>
          <div className="flex items-start justify-between gap-5 rounded-xl border bg-card p-4 sm:p-5">
            <div className="space-y-1">
              <Label htmlFor="auto-finalize">Finalize automatically</Label>
              <p
                id="auto-finalize-help"
                className="text-sm leading-6 text-muted-foreground"
              >
                {values.auto_finalize_enabled
                  ? "Completed events are finalized after the waiting period below."
                  : "Records stay open until an organiser finalizes them."}
              </p>
            </div>
            <Switch
              id="auto-finalize"
              aria-describedby="auto-finalize-help"
              checked={values.auto_finalize_enabled}
              disabled={disabled}
              onCheckedChange={(auto_finalize_enabled) =>
                setValues((current) => ({ ...current, auto_finalize_enabled }))
              }
            />
          </div>
          {values.auto_finalize_enabled && (
            <div className="space-y-2 rounded-xl border bg-card p-4 sm:p-5">
              <Label htmlFor="auto-finalize-days">
                Days after the event ends
              </Label>
              <Input
                id="auto-finalize-days"
                type="number"
                inputMode="numeric"
                min={MIN_FINALIZE_DAYS}
                max={MAX_FINALIZE_DAYS}
                step={1}
                className="w-32"
                value={values.auto_finalize_after_days}
                disabled={disabled}
                aria-describedby="auto-finalize-days-help"
                aria-invalid={Boolean(validation) || undefined}
                onChange={(event) =>
                  setValues((current) => ({
                    ...current,
                    auto_finalize_after_days: event.target.value,
                  }))
                }
              />
              <p
                id="auto-finalize-days-help"
                className="text-sm leading-6 text-muted-foreground"
              >
                From {MIN_FINALIZE_DAYS} to {MAX_FINALIZE_DAYS} days. This gives
                coordinators time to correct attendance before it is locked.
              </p>
            </div>
          )}
        </section>
        <section className="space-y-2 text-sm leading-6">
          <h2 className="font-semibold">What finalizing does</h2>
          <p className="text-muted-foreground">
            Finalizing locks an event&apos;s attendance and service hours so
            they can no longer be changed. The event report can still be
            submitted, and certificates can still be requested and issued.
          </p>
          <p className="text-muted-foreground">
            Events with attendance that still needs review are never finalized
            automatically; resolve those records first. Organisers can also
            finalize a completed event earlier from the events list.
          </p>
        </section>
        {!canEdit && (
          <p className="text-sm text-muted-foreground">
            You have view-only access to these settings.
          </p>
        )}
        {errorMessage && (
          <div role="alert" className="space-y-2 text-sm text-destructive">
            <p>{errorMessage}</p>
            {conflict && (
              <Button
                type="button"
                variant="outline"
                onClick={() => setConfirmation("reload")}
              >
                Reload latest settings
              </Button>
            )}
          </div>
        )}
        {canEdit && (
          <div className="flex flex-wrap justify-end gap-3 border-t pt-5">
            <Button
              type="button"
              variant="outline"
              disabled={mutation.isPending || !dirty}
              onClick={() => {
                setValues(baseline)
                mutation.reset()
                setValidation("")
              }}
            >
              Discard changes
            </Button>
            <Button
              type="submit"
              loading={mutation.isPending}
              disabled={!dirty}
            >
              Save settings
            </Button>
          </div>
        )}
        {updatedAt && (
          <p className="text-xs text-muted-foreground">
            Last updated {formatDate(updatedAt)}
          </p>
        )}
      </form>
      {confirmation && (
        <ReviewConfirmation
          title={
            confirmation === "reload"
              ? "Reload latest settings?"
              : "Discard your changes?"
          }
          description="Your unsaved changes will be discarded."
          confirmLabel={
            confirmation === "reload" ? "Reload settings" : "Discard and leave"
          }
          withComment={false}
          pending={mutation.isPending}
          onCancel={() => setConfirmation(null)}
          onConfirm={async () => {
            if (confirmation === "reload") await onReload()
            else router.push("/dashboard")
          }}
        />
      )}
    </CatalogEditorSection>
  )
}
