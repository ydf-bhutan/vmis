"use client"

import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { FileClock } from "lucide-react"
import { toast } from "sonner"

import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { StatusBadge } from "@/components/ui/status-badge"
import { Switch } from "@/components/ui/switch"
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

const schedules = {
  hourly: "Hourly, on the hour",
  daily: "Daily at 00:00",
  weekly: "Monday at 00:00",
} as const

function time(value: string | null | undefined) {
  return value
    ? new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "medium",
        timeZone: "UTC",
      }).format(new Date(value)) + " UTC"
    : "None"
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
    <main className="mx-auto w-full max-w-[900px] space-y-7 p-5 pb-24 sm:p-7 sm:pb-24 lg:p-8 lg:pb-24">
      <header className="space-y-1">
        <PageTitle icon={FileClock}>Audit Log Settings</PageTitle>
        <p className="text-sm text-muted-foreground">
          Set how long audit events are kept and review scheduled cleanup.
        </p>
      </header>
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
            <section
              aria-labelledby="audit-cleanup-status"
              className="space-y-4 border-t pt-5"
            >
              <h2 id="audit-cleanup-status" className="font-semibold">
                Cleanup status
              </h2>
              {query.isError && (
                <p role="alert" className="text-sm text-destructive">
                  Could not refresh cleanup status.
                </p>
              )}
              <dl className="grid gap-4 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-muted-foreground">Automatic cleanup</dt>
                  <dd>
                    <StatusBadge>
                      {settings.enabled ? "Enabled" : "Paused"}
                    </StatusBadge>
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Next scheduled run</dt>
                  <dd>{time(settings.next_run_at)}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Last run started</dt>
                  <dd>{time(last?.started_at)}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Last successful run</dt>
                  <dd>{time(settings.last_successful_run?.finished_at)}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Last run outcome</dt>
                  <dd>
                    {last ? (
                      <StatusBadge className="capitalize">
                        {last.status}
                      </StatusBadge>
                    ) : (
                      "None"
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">
                    Audit records deleted in last run
                  </dt>
                  <dd>{last?.deleted_count.toLocaleString() ?? "None"}</dd>
                </div>
              </dl>
              {last?.failure_code && (
                <p role="alert" className="text-sm text-destructive">
                  A cleanup batch failed and will retry automatically. If it
                  persists, check the maintenance worker using run ID {last.id}.
                </p>
              )}
            </section>
          </>
        )}
      </QueryState>
    </main>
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
    <form
      onSubmit={submit}
      className="space-y-5 border-t pt-5"
      aria-labelledby="audit-retention-policy"
    >
      <h2 id="audit-retention-policy" className="font-semibold">
        Retention policy
      </h2>
      <div className="grid gap-5 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="audit-days">Retention period in days *</Label>
          <Input
            id="audit-days"
            type="number"
            min={7}
            max={3650}
            step={1}
            required
            value={days}
            disabled={busy}
            onChange={(event) => {
              preview.reset()
              setDays(event.target.value)
            }}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="audit-schedule">
            Cleanup schedule ({settings.timezone}) *
          </Label>
          <Select
            value={schedule}
            disabled={busy}
            onValueChange={(value) => {
              if (value) {
                preview.reset()
                setSchedule(value)
              }
            }}
          >
            <SelectTrigger id="audit-schedule" className="w-full">
              <SelectValue>{schedules[schedule]}</SelectValue>
            </SelectTrigger>
            <SelectContent>
              {Object.entries(schedules).map(([value, label]) => (
                <SelectItem key={value} value={value}>
                  {label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>
      <div className="flex items-center gap-3">
        <Switch
          id="audit-cleanup"
          checked={enabled}
          disabled={busy}
          onCheckedChange={(checked) => {
            preview.reset()
            setEnabled(checked)
          }}
        />
        <Label htmlFor="audit-cleanup">Enable scheduled deletion</Label>
      </div>
      {needsPreview && (
        <p className="text-sm text-muted-foreground">
          Review the cutoff before saving. Cleanup permanently deletes audit
          entries older than the retention period.
        </p>
      )}
      {matchingPreview && preview.data && (
        <div role="status" className="space-y-1 rounded-md border p-3 text-sm">
          <p>Preview cutoff {time(preview.data.cutoff)}</p>
          <p>
            {preview.data.eligible_count.toLocaleString()} audit records are
            currently eligible. The worker recalculates eligibility when the run
            starts.
          </p>
        </div>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error.message}
        </p>
      )}
      {conflict && (
        <Button
          type="button"
          variant="outline"
          disabled={busy}
          onClick={() => reload.mutate()}
        >
          Reload saved settings
        </Button>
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
