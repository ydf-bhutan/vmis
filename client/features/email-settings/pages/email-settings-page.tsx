"use client"

import { useId, useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Mail, RefreshCw } from "lucide-react"
import { toast } from "sonner"

import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import {
  QueryState,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import { formatDate, managementError } from "@/features/management/lib/workflow"
import { Can } from "@/features/permissions/components/can"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"

import {
  getEmailQuota,
  getEmailSettings,
  resetEmailSettings,
  saveEmailSettings,
  type EmailOptions,
  type EmailQuota,
  type EmailSettings,
} from "../api/email-settings-api"
import { FailedEmails } from "../components/failed-emails"
import { SettingsSection } from "../components/settings-section"
import { TestEmail } from "../components/test-email"

const quotaFields = [
  ["email_rate_per_minute", "Send attempts per minute", 1, 1000],
  ["email_daily_limit", "Send attempts per 24 hours", 1, 100000],
  [
    "email_critical_rate_reserve",
    "Reserved for account emails per minute",
    0,
    999,
  ],
  [
    "email_critical_daily_reserve",
    "Reserved for account emails per 24 hours",
    0,
    99999,
  ],
] as const

const deliveryFields = [
  ["notification_max_inflight", "Email broker slots", 1, 1000],
  [
    "email_critical_inflight_reserve",
    "Broker slots reserved for account email",
    0,
    999,
  ],
  ["email_smtp_timeout_seconds", "SMTP timeout (seconds)", 5, 120],
  ["email_job_lease_seconds", "Job lease (seconds)", 30, 900],
  ["email_max_attempts", "Maximum attempts per email", 1, 10],
  ["email_retry_base_seconds", "Initial retry delay (seconds)", 1, 3600],
  ["email_retry_max_seconds", "Maximum retry delay (seconds)", 30, 86400],
  [
    "email_verification_ttl_seconds",
    "Verification code lifetime (seconds)",
    60,
    600,
  ],
] as const

function time(value: string | null) {
  return value ? formatDate(value) : "None"
}

export function EmailSettingsPage() {
  return (
    <PermissionGate
      permissions={["email_delivery.manage", "emails.read"]}
      mode="any"
    >
      <EmailSettingsContent />
    </PermissionGate>
  )
}

function EmailSettingsContent() {
  const userId = useCurrentUser().data?.id
  const client = useQueryClient()
  const canManageSettings = usePermissions().can("email_delivery.manage")
  const settingsKey = ["email-delivery", userId, "settings"]
  const quotaKey = ["email-delivery", userId, "quota"]
  const settings = useQuery({
    queryKey: settingsKey,
    queryFn: ({ signal }) => getEmailSettings(signal),
    enabled: Boolean(userId) && canManageSettings,
    refetchOnWindowFocus: false,
  })
  const quota = useQuery({
    queryKey: quotaKey,
    queryFn: ({ signal }) => getEmailQuota(signal),
    enabled: Boolean(userId) && canManageSettings,
    refetchInterval: 30_000,
  })
  const [reload, setReload] = useState(0)

  function updated(data: EmailSettings) {
    client.setQueryData(settingsKey, data)
    void client.invalidateQueries({ queryKey: quotaKey })
  }

  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 space-y-7 p-5 pb-24 sm:p-7 sm:pb-24 lg:p-8 lg:pb-24">
      <header className="space-y-1">
        <PageTitle icon={Mail}>Email Settings</PageTitle>
        <p className="text-sm text-muted-foreground">
          {canManageSettings
            ? "Manage the sender, reserve capacity for account emails, and monitor delivery."
            : "See the emails that could not be sent."}
        </p>
      </header>
      {canManageSettings && (
        <>
          <SettingsSection title="Quota and queue">
            <QueryState
              loading={quota.isPending}
              error={quota.error}
              retry={() => void quota.refetch()}
            >
              {quota.data && (
                <QuotaSummary
                  quota={quota.data}
                  refresh={() => void quota.refetch()}
                  refreshing={quota.isFetching}
                />
              )}
            </QueryState>
          </SettingsSection>
          <TestEmail />
        </>
      )}
      <Can permission="emails.read">
        <FailedEmails />
      </Can>
      {canManageSettings && (
        <QueryState
          loading={settings.isPending}
          error={settings.data ? undefined : settings.error}
          retry={() => void settings.refetch()}
        >
          {settings.data && (
            <SettingsEditor
              key={`${userId}:${settings.data.version}:${reload}`}
              initial={settings.data}
              onSave={updated}
              onDiscard={() => setReload((value) => value + 1)}
              onReload={async () => {
                const result = await settings.refetch()
                if (result.error) throw result.error
                setReload((value) => value + 1)
              }}
            />
          )}
        </QueryState>
      )}
    </main>
  )
}

function QuotaSummary({
  quota,
  refresh,
  refreshing,
}: {
  quota: EmailQuota
  refresh: () => void
  refreshing: boolean
}) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm">
          {quota.enabled ? "Delivery enabled" : "Delivery paused"}
        </p>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={refresh}
          disabled={refreshing}
        >
          <RefreshCw />
          Refresh
        </Button>
      </div>
      {quota.pause && (
        <p className="text-sm" role="status">
          Sending is paused. {quota.pause.problem} VMIS will try again at{" "}
          {time(quota.pause.retry_at)}.
        </p>
      )}
      <dl className="grid gap-4 text-sm sm:grid-cols-2">
        {quota.windows.map((window) => (
          <div key={window.window}>
            <dt className="text-muted-foreground">
              {window.window === "minute"
                ? "Rolling minute"
                : "Rolling 24 hours"}
            </dt>
            <dd className="font-medium">
              {window.used.toLocaleString()} of {window.limit.toLocaleString()}{" "}
              attempts used
            </dd>
            <dd className="text-muted-foreground">
              {window.critical_used.toLocaleString()} account email attempts ·{" "}
              {window.reserved.toLocaleString()} slots reserved
            </dd>
          </div>
        ))}
        <div>
          <dt className="text-muted-foreground">Oldest ready account email</dt>
          <dd>{time(quota.oldest_ready_critical_at)}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Last accepted by SMTP</dt>
          <dd>{time(quota.last_accepted_at)}</dd>
        </div>
      </dl>
      <dl className="grid grid-cols-2 gap-4 border-t pt-4 text-sm sm:grid-cols-5">
        {Object.entries({
          PENDING: "Pending",
          PROCESSING: "Processing",
          SENT: "Accepted",
          FAILED: "Failed",
          CANCELLED: "Cancelled",
        }).map(([status, label]) => (
          <div key={status}>
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="font-medium tabular-nums">
              {(quota.counts[status] ?? 0).toLocaleString()}
            </dd>
          </div>
        ))}
      </dl>
      <p className="text-sm text-muted-foreground">
        Quota usage covers attempts made by VMIS for this sender. Google
        Workspace tracks its own account limits.
      </p>
    </div>
  )
}

function EmailSelect<T extends string>({
  label,
  value,
  choices,
  onChange,
}: {
  label: string
  value: T
  choices: Record<T, string>
  onChange: (value: T) => void
}) {
  const id = useId()
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      <Select
        items={choices}
        value={value}
        onValueChange={(next) => next && onChange(next)}
      >
        <SelectTrigger id={id} className="w-full">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {(Object.keys(choices) as T[]).map((choice) => (
            <SelectItem value={choice} key={choice}>
              {choices[choice]}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  )
}

function SettingsEditor({
  initial,
  onSave,
  onReload,
  onDiscard,
}: {
  initial: EmailSettings
  onSave: (next: EmailSettings) => void
  onReload: () => Promise<void>
  /** Reopens the form with the saved values. */
  onDiscard: () => void
}) {
  const {
    version,
    source,
    updated_at,
    password_source,
    can_store_password,
    allowed_smtp_hosts,
    ...defaults
  } = initial
  const [enabled, setEnabled] = useState(defaults.email_enabled)
  const [host, setHost] = useState(defaults.email_smtp_host)
  const [security, setSecurity] = useState(defaults.email_smtp_security)
  const [auth, setAuth] = useState(defaults.email_smtp_auth)
  const [isResetting, setIsResetting] = useState(false)
  const [reloading, setReloading] = useState(false)
  const [saving, setSaving] = useState(false)
  // Most inputs are uncontrolled, so typing marks the form as changed.
  const [typed, setTyped] = useState(false)
  const dirty =
    typed ||
    enabled !== defaults.email_enabled ||
    host !== defaults.email_smtp_host ||
    security !== defaults.email_smtp_security ||
    auth !== defaults.email_smtp_auth
  const [saveError, setSaveError] = useState<unknown>(null)
  const reset = useMutation({
    mutationFn: resetEmailSettings,
    onSuccess(data) {
      onSave(data)
      toast.success("Environment defaults restored")
    },
  })
  const busy = saving || reset.isPending || reloading
  const fields = [...quotaFields, ...deliveryFields]

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = new FormData(event.currentTarget)
    const values = Object.fromEntries(
      fields.map(([key]) => [key, Number(form.get(key))])
    ) as Pick<EmailOptions, (typeof fields)[number][0]>
    setSaving(true)
    setSaveError(null)
    try {
      // Send the password directly so it never enters the query mutation cache.
      const data = await saveEmailSettings({
        ...values,
        version,
        email_enabled: enabled,
        email_smtp_host: host,
        email_smtp_security: security,
        email_smtp_auth: auth,
        email_smtp_port: Number(form.get("email_smtp_port")),
        email_smtp_username:
          auth === "PASSWORD"
            ? String(form.get("email_smtp_username") ?? "").trim() || null
            : null,
        email_from_address:
          String(form.get("email_from_address") ?? "").trim() || null,
        email_reply_to_address:
          String(form.get("email_reply_to_address") ?? "").trim() || null,
        email_from_name: String(form.get("email_from_name") ?? "").trim(),
        smtp_password:
          auth === "PASSWORD"
            ? String(form.get("smtp_password") ?? "") || null
            : null,
        use_environment_password: form.get("use_environment_password") === "on",
      })
      onSave(data)
      toast.success("Email settings saved")
    } catch (error) {
      setSaveError(error)
    } finally {
      setSaving(false)
    }
  }

  function numberFields(list: typeof quotaFields | typeof deliveryFields) {
    return (
      <div className="grid gap-4 sm:grid-cols-2">
        {list.map(([key, label, min, max]) => (
          <div className="space-y-2" key={key}>
            <Label htmlFor={key}>{label}</Label>
            <Input
              id={key}
              name={key}
              type="number"
              step={1}
              min={min}
              max={max}
              defaultValue={defaults[key]}
              required
            />
          </div>
        ))}
      </div>
    )
  }

  return (
    <form
      onSubmit={submit}
      onChange={(event) => {
        const field: EventTarget = event.target
        if (field instanceof HTMLInputElement && field.name) setTyped(true)
      }}
      autoComplete="off"
      className="space-y-6"
    >
      <fieldset disabled={busy} className="min-w-0 space-y-6">
        <SettingsSection
          title="Sender and SMTP"
          description={
            source === "saved"
              ? `Saved settings override environment defaults. Updated ${time(updated_at)}.`
              : "Using deployment environment defaults."
          }
        >
          <div className="flex items-center gap-3">
            <Switch
              id="email-enabled"
              checked={enabled}
              onCheckedChange={setEnabled}
            />
            <Label htmlFor="email-enabled">Enable outbound email</Label>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <EmailSelect
              label="SMTP server"
              value={host}
              choices={Object.fromEntries(
                [...new Set([...allowed_smtp_hosts, host])].map((value) => [
                  value,
                  value,
                ])
              )}
              onChange={(value) => {
                setHost(value)
                if (value !== "smtp-relay.gmail.com") setAuth("PASSWORD")
              }}
            />
            <EmailSelect
              label="Authentication"
              value={auth}
              choices={{
                PASSWORD: "SMTP password",
                IP_RELAY: "Google Workspace IP relay",
              }}
              onChange={(value) => {
                setAuth(value)
                if (value === "IP_RELAY") {
                  setHost("smtp-relay.gmail.com")
                  setSecurity("STARTTLS")
                }
              }}
            />
            <EmailSelect
              label="Encryption"
              value={security}
              choices={{ STARTTLS: "STARTTLS", TLS: "Implicit TLS" }}
              onChange={setSecurity}
            />
            <div className="space-y-2">
              <Label htmlFor="email_smtp_port">SMTP port</Label>
              <Input
                key={`${host}:${security}`}
                id="email_smtp_port"
                name="email_smtp_port"
                type="number"
                min={1}
                max={65535}
                defaultValue={
                  host === defaults.email_smtp_host &&
                  security === defaults.email_smtp_security
                    ? defaults.email_smtp_port
                    : security === "TLS"
                      ? 465
                      : 587
                }
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="email_from_name">Sender name</Label>
              <Input
                id="email_from_name"
                name="email_from_name"
                defaultValue={defaults.email_from_name}
                maxLength={100}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="email_from_address">From address</Label>
              <Input
                id="email_from_address"
                name="email_from_address"
                type="email"
                defaultValue={defaults.email_from_address ?? ""}
                required={enabled}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="email_reply_to_address">Reply-to address</Label>
              <Input
                id="email_reply_to_address"
                name="email_reply_to_address"
                type="email"
                defaultValue={defaults.email_reply_to_address ?? ""}
                aria-describedby="email_reply_to_help"
              />
              <p
                id="email_reply_to_help"
                className="text-sm text-muted-foreground"
              >
                Replies to VMIS emails go here. Leave blank to use the From
                address.
              </p>
            </div>
            {auth === "PASSWORD" && (
              <>
                <div className="space-y-2">
                  <Label htmlFor="email_smtp_username">SMTP username</Label>
                  <Input
                    id="email_smtp_username"
                    name="email_smtp_username"
                    type="email"
                    defaultValue={defaults.email_smtp_username ?? ""}
                    required={enabled}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="smtp_password">New SMTP password</Label>
                  <Input
                    id="smtp_password"
                    name="smtp_password"
                    type="password"
                    autoComplete="new-password"
                    maxLength={512}
                    disabled={!can_store_password}
                  />
                  <p className="text-sm text-muted-foreground">
                    {!can_store_password
                      ? "A deployment encryption key is required to save a password here."
                      : password_source === "saved"
                        ? "An encrypted password is saved. Leave blank to keep it."
                        : password_source === "environment"
                          ? "Using the environment password. Enter a new password to replace it."
                          : "Enter the SMTP password for this sender."}
                  </p>
                </div>
                {password_source === "saved" && (
                  <label className="flex items-center gap-3 text-sm">
                    <Switch name="use_environment_password" />
                    Use the environment password for this sender
                  </label>
                )}
              </>
            )}
          </div>
        </SettingsSection>
        <SettingsSection
          title="Sending limits"
          description="Regular mail must leave the reserved capacity available for verification, invitations, and recovery."
        >
          {numberFields(quotaFields)}
        </SettingsSection>
        <SettingsSection title="Retries and expiry">
          {numberFields(deliveryFields)}
        </SettingsSection>
      </fieldset>
      {saveError != null && (
        <p role="alert" className="text-sm text-destructive">
          {managementError(saveError)}
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        {source === "saved" && (
          <Button
            type="button"
            variant="outline"
            disabled={busy}
            onClick={() => setIsResetting(true)}
          >
            Restore environment defaults
          </Button>
        )}
        {saveError instanceof ApiError && saveError.status === 409 && (
          <Button
            type="button"
            variant="outline"
            disabled={busy}
            onClick={async () => {
              setReloading(true)
              try {
                await onReload()
              } catch (error) {
                toast.error(managementError(error))
              } finally {
                setReloading(false)
              }
            }}
          >
            Reload settings
          </Button>
        )}
      </div>
      <FormActions
        changes={{ dirty, discard: onDiscard }}
        pending={saving}
        disabled={busy}
        submitLabel="Save email settings"
      />
      {isResetting && (
        <ReviewConfirmation
          title="Restore environment defaults?"
          description="This removes saved email overrides and the encrypted SMTP password. Delivery will use the deployment settings."
          confirmLabel="Restore defaults"
          pending={reset.isPending}
          withComment={false}
          onCancel={() => setIsResetting(false)}
          onConfirm={() => reset.mutateAsync(version)}
        />
      )}
    </form>
  )
}
