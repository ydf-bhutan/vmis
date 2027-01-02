"use client"

import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Archive, FileClock, History } from "lucide-react"
import { toast } from "sonner"

import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import {
  settingHelpId,
  SettingRow,
  SettingSelect,
  SettingSwitch,
  SettingsError,
  SettingsFacts,
  SettingsNote,
  SettingsPage,
  SettingsSection,
  UnitInput,
} from "@/components/settings"
import { StatusBadge } from "@/components/ui/status-badge"
import { QueryState } from "@/features/management/components/workflow-ui"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"
import {
  getAuditSettings,
  previewAuditCleanup,
  saveAuditSettings,
  type RetentionOptions,
  type RetentionSettings,
} from "../api/audit-settings-api"

const schedules = [
  { value: "hourly", label: "Every hour, on the hour" },
  { value: "daily", label: "Every day at 00:00" },
  { value: "weekly", label: "Every Monday at 00:00" },
] as const

/** Puts a long number of days in more familiar terms. */
function roughly(days: number) {
  if (!Number.isInteger(days) || days < 60 || days > 3650) return ""
  const months = Math.round(days / 30.4)
  if (months < 12) return ` ${days} days is about ${months} months.`
  const years = Math.round((days / 365) * 10) / 10
  return ` ${days.toLocaleString()} days is about ${years} ${years === 1 ? "year" : "years"}.`
}

function time(value: string | null | undefined) {
  return value
    ? new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "medium",
        timeZone: "UTC",
      }).format(new Date(value)) + " UTC"
    : "None yet"
}

export function AuditLogSettingsPage() {
  return (
    <PermissionGate permissions="audit_logs.retention.manage">
      <AuditSettingsContent />
    </PermissionGate>
  )
}

function AuditSettingsContent() {
  const userId = useCurrentUser().data?.id
  const client = useQueryClient()
  const queryKey = ["audit-logs", userId, "settings"] as const
  const query = useQuery({
    queryKey,
    queryFn: ({ signal }) => getAuditSettings(signal),
    enabled: Boolean(userId),
    refetchInterval: 30_000,
  })
  const [reload, setReload] = useState(0)
  const settings = query.data
  const last = settings?.last_run

  return (
    <SettingsPage
      title="Audit log settings"
      icon={FileClock}
      description="The audit log records who did what in VMIS. Choose how long those records are kept and when old ones are deleted."
    >
      <QueryState
        loading={query.isPending}
        error={settings ? undefined : query.error}
        retry={() => void query.refetch()}
      >
        {settings && (
          <>
            <RetentionEditor
              key={`${userId}:${reload}`}
              settings={settings}
              onSaved={(data) => client.setQueryData(queryKey, data)}
              onReload={async () => {
                const result = await query.refetch()
                if (result.error) throw result.error
                setReload((value) => value + 1)
              }}
            />
            <SettingsSection
              title="Cleanup status"
              icon={History}
              description="What the automatic cleanup did last, and when it runs next."
              action={
                <StatusBadge>
                  {settings.enabled ? "Enabled" : "Paused"}
                </StatusBadge>
              }
            >
              {query.isError && (
                <p
                  role="alert"
                  className="px-4 py-3 text-sm text-destructive @lg:px-5"
                >
                  Could not refresh cleanup status.
                </p>
              )}
              <SettingsFacts
                items={[
                  {
                    label: "Next scheduled run",
                    value: settings.next_run_at
                      ? time(settings.next_run_at)
                      : "Not scheduled",
                  },
                  {
                    label: "Last successful run",
                    value: time(settings.last_successful_run?.finished_at),
                  },
                  {
                    label: "Last run started",
                    value: time(last?.started_at),
                  },
                  {
                    label: "Last run outcome",
                    value: last ? (
                      <StatusBadge className="capitalize">
                        {last.status}
                      </StatusBadge>
                    ) : (
                      "None yet"
                    ),
                  },
                  {
                    label: "Records deleted in last run",
                    value: last?.deleted_count.toLocaleString() ?? "None yet",
                  },
                ]}
              />
              {last?.failure_code && (
                <p
                  role="alert"
                  className="px-4 py-3 text-sm text-destructive @lg:px-5"
                >
                  A cleanup batch failed and will retry automatically. If it
                  persists, check the maintenance worker using run ID {last.id}.
                </p>
              )}
            </SettingsSection>
          </>
        )}
      </QueryState>
    </SettingsPage>
  )
}

function RetentionEditor({
  settings,
  onSaved,
  onReload,
}: {
  settings: RetentionSettings
  onSaved: (data: RetentionSettings) => void
  onReload: () => Promise<void>
}) {
  const [days, setDays] = useState(String(settings.retention_days))
  const [schedule, setSchedule] = useState(settings.schedule)
  const [enabled, setEnabled] = useState(settings.enabled)
  const [version, setVersion] = useState(settings.version)
  const [initial, setInitial] = useState<RetentionOptions>(settings)
  const daysValue = Number(days)
  const draft: RetentionOptions = {
    retention_days: daysValue,
    enabled,
    schedule,
  }
  const needsPreview =
    (enabled && !initial.enabled) || daysValue < initial.retention_days
  const valid =
    Number.isInteger(daysValue) && daysValue >= 7 && daysValue <= 3650
  const preview = useMutation({ mutationFn: previewAuditCleanup })
  const save = useMutation({
    mutationFn: (confirmed: boolean) =>
      saveAuditSettings(draft, version, confirmed),
    onSuccess: (data) => {
      setVersion(data.version)
      setInitial(data)
      changes.markSaved({
        days: String(data.retention_days),
        schedule: data.schedule,
        enabled: data.enabled,
      })
      preview.reset()
      onSaved(data)
      toast.success("Audit log settings saved.")
    },
  })
  const reload = useMutation({ mutationFn: onReload })
  const error = save.error ?? preview.error ?? reload.error
  const busy = save.isPending || preview.isPending || reload.isPending
  const conflict = save.error instanceof ApiError && save.error.status === 409
  const matchingPreview =
    preview.data &&
    preview.variables &&
    preview.variables.retention_days === daysValue &&
    preview.variables.enabled === enabled &&
    preview.variables.schedule === schedule

  const changes = useFormChanges({ days, schedule, enabled }, (next) => {
    setDays(next.days)
    setSchedule(next.schedule)
    setEnabled(next.enabled)
    preview.reset()
    save.reset()
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!valid || busy || conflict) return
    if (needsPreview && !matchingPreview) {
      preview.mutate(draft)
      return
    }
    save.mutate(needsPreview && Boolean(matchingPreview))
  }

  return (
    <form onSubmit={submit} className="mb-0 space-y-6">
      <SettingsSection
        title="Retention policy"
        icon={Archive}
        description="Old records are deleted for good. Export them first if you need a copy."
      >
        <SettingSwitch
          id="audit-cleanup"
          label="Enable scheduled deletion"
          description={
            enabled
              ? "Records older than the retention period are deleted on the schedule below."
              : "Nothing is deleted. Audit records are kept until you turn this on."
          }
          checked={enabled}
          disabled={busy}
          onCheckedChange={(checked) => {
            preview.reset()
            setEnabled(checked)
          }}
        />
        <SettingRow
          id="audit-days"
          label="Retention period"
          description={`How long each record is kept, from 7 to 3,650 days.${roughly(daysValue)}`}
        >
          <UnitInput
            id="audit-days"
            type="number"
            inputMode="numeric"
            unit="days"
            min={7}
            max={3650}
            step={1}
            required
            value={days}
            disabled={busy}
            aria-describedby={settingHelpId("audit-days")}
            aria-invalid={!valid || undefined}
            onChange={(event) => {
              preview.reset()
              setDays(event.target.value)
            }}
          />
        </SettingRow>
        <SettingSelect
          id="audit-schedule"
          label="Cleanup schedule"
          description={`How often VMIS looks for records to delete. Times use the ${settings.timezone} time zone.`}
          value={schedule}
          options={schedules}
          disabled={busy}
          onChange={(value) => {
            preview.reset()
            setSchedule(value)
          }}
        />
        {needsPreview && !matchingPreview && (
          <SettingsNote>
            <p>
              This change can delete existing records. You will see how many are
              affected before anything is saved.
            </p>
          </SettingsNote>
        )}
        {matchingPreview && preview.data && (
          <div
            role="status"
            className="space-y-1 bg-accent/50 px-4 py-4 text-sm leading-5 @lg:px-5"
          >
            <p className="font-medium">
              {preview.data.eligible_count.toLocaleString()} audit records are
              currently eligible for deletion.
            </p>
            <p className="text-muted-foreground">
              These were recorded before {time(preview.data.cutoff)}. The number
              is checked again when the cleanup runs.
            </p>
          </div>
        )}
      </SettingsSection>
      {error && (
        <SettingsError
          message={error.message}
          reloadLabel="Reload saved settings"
          onReload={conflict ? () => reload.mutate() : undefined}
          disabled={busy}
        />
      )}
      <FormActions
        contentBelow
        changes={changes}
        pending={busy}
        disabled={!valid || conflict}
        submitLabel={
          save.isPending
            ? "Saving…"
            : preview.isPending
              ? "Checking cutoff…"
              : needsPreview
                ? matchingPreview
                  ? "Confirm and save"
                  : "Preview cleanup"
                : "Save settings"
        }
      />
    </form>
  )
}
