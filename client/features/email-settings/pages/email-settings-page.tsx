"use client"

import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  Activity,
  AtSign,
  Gauge,
  KeyRound,
  Mail,
  RefreshCw,
  RotateCcw,
  Server,
  Timer,
} from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { Input } from "@/components/ui/input"
import { Progress } from "@/components/ui/progress"
import { StatusBadge } from "@/components/ui/status-badge"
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
  SettingsTab,
  SettingsTabs,
  UnitInput,
} from "@/components/settings"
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
import { TestEmail } from "../components/test-email"

type NumberField = {
  key: keyof {
    [
      Key in keyof EmailOptions as EmailOptions[Key] extends number
        ? Key
        : never
    ]: true
  }
  label: string
  description: string
  unit: string
  min: number
  max: number
}

const quotaFields: NumberField[] = [
  {
    key: "email_rate_per_minute",
    label: "Send attempts per minute",
    description:
      "The most emails VMIS tries to send in one minute. Stay within what your mail provider allows.",
    unit: "emails",
    min: 1,
    max: 1000,
  },
  {
    key: "email_daily_limit",
    label: "Send attempts per 24 hours",
    description: "The most emails VMIS tries to send in any 24 hours.",
    unit: "emails",
    min: 1,
    max: 100000,
  },
  {
    key: "notification_max_inflight",
    label: "Emails handled at once",
    description: "How many emails can be in progress at the same time.",
    unit: "emails",
    min: 1,
    max: 1000,
  },
]

const accountFields: NumberField[] = [
  {
    key: "email_verification_ttl_seconds",
    label: "Verification code lifetime",
    description:
      "How long an emailed code works, from 60 to 600 seconds (10 minutes).",
    unit: "seconds",
    min: 60,
    max: 600,
  },
  {
    key: "email_critical_rate_reserve",
    label: "Reserved for account emails per minute",
    description: "Part of the minute limit that other emails cannot use.",
    unit: "emails",
    min: 0,
    max: 999,
  },
  {
    key: "email_critical_daily_reserve",
    label: "Reserved for account emails per 24 hours",
    description: "Part of the 24-hour limit that other emails cannot use.",
    unit: "emails",
    min: 0,
    max: 99999,
  },
  {
    key: "email_critical_inflight_reserve",
    label: "Reserved for account emails at once",
    description:
      "How many of the emails handled at once are kept for account emails. Must be lower than that limit.",
    unit: "emails",
    min: 0,
    max: 999,
  },
]

const deliveryFields: NumberField[] = [
  {
    key: "email_max_attempts",
    label: "Maximum attempts per email",
    description:
      "How many times VMIS tries one email before listing it under Failed emails.",
    unit: "attempts",
    min: 1,
    max: 10,
  },
  {
    key: "email_retry_base_seconds",
    label: "Initial retry delay",
    description: "How long to wait before the first retry.",
    unit: "seconds",
    min: 1,
    max: 3600,
  },
  {
    key: "email_retry_max_seconds",
    label: "Maximum retry delay",
    description: "The longest wait between two retries.",
    unit: "seconds",
    min: 30,
    max: 86400,
  },
  {
    key: "email_smtp_timeout_seconds",
    label: "Mail server timeout",
    description: "How long to wait for the mail server to respond.",
    unit: "seconds",
    min: 5,
    max: 120,
  },
  {
    key: "email_job_lease_seconds",
    label: "Time allowed per email",
    description:
      "If sending takes longer than this, VMIS assumes it stopped and picks the email up again. Keep it more than twice the mail server timeout.",
    unit: "seconds",
    min: 30,
    max: 900,
  },
]

const tabs = [
  { value: "delivery", label: "Delivery" },
  { value: "sender", label: "Sender" },
  { value: "limits", label: "Limits" },
]

function time(value: string | null) {
  return value ? formatDate(value) : "None yet"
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
    <SettingsPage
      title="Email settings"
      icon={Mail}
      description={
        canManageSettings
          ? "Set up the address and mail server VMIS sends from, control how much it sends, and check that emails are getting through."
          : "See the emails that could not be sent."
      }
    >
      {canManageSettings ? (
        <SettingsTabs label="Email settings" tabs={tabs}>
          <SettingsTab value="delivery">
            <SettingsSection
              title="Delivery status"
              icon={Activity}
              description="How sending is going now. This updates every 30 seconds."
              action={
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void quota.refetch()}
                  disabled={quota.isFetching}
                >
                  <RefreshCw />
                  Refresh
                </Button>
              }
            >
              {quota.data ? (
                <QuotaSummary quota={quota.data} />
              ) : (
                <div className="p-4 @lg:p-5">
                  <QueryState
                    loading={quota.isPending}
                    error={quota.error}
                    retry={() => void quota.refetch()}
                  />
                </div>
              )}
            </SettingsSection>
            <TestEmail />
            <Can permission="emails.read">
              <FailedEmails />
            </Can>
          </SettingsTab>
          {settings.data ? (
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
          ) : (
            ["sender", "limits"].map((value) => (
              <SettingsTab key={value} value={value}>
                <QueryState
                  loading={settings.isPending}
                  error={settings.error}
                  retry={() => void settings.refetch()}
                />
              </SettingsTab>
            ))
          )}
        </SettingsTabs>
      ) : (
        <FailedEmails />
      )}
    </SettingsPage>
  )
}

function QuotaSummary({ quota }: { quota: EmailQuota }) {
  return (
    <>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-4 text-sm @lg:px-5">
        <StatusBadge>
          {!quota.enabled
            ? "Delivery turned off"
            : quota.pause
              ? "Delivery paused"
              : "Delivery enabled"}
        </StatusBadge>
        {quota.pause && (
          <p role="status" className="min-w-0">
            {quota.pause.problem} VMIS will try again at{" "}
            {time(quota.pause.retry_at)}.
          </p>
        )}
      </div>
      <dl className="grid gap-x-8 gap-y-5 px-4 py-4 text-sm @lg:grid-cols-2 @lg:px-5">
        {quota.windows.map((window) => {
          const name =
            window.window === "minute" ? "Last minute" : "Last 24 hours"
          return (
            <div key={window.window} className="space-y-1.5">
              <dt className="text-muted-foreground">{name}</dt>
              <dd className="font-medium tabular-nums">
                {window.used.toLocaleString()} of{" "}
                {window.limit.toLocaleString()} attempts used
              </dd>
              <dd>
                <Progress
                  aria-label={`${name} limit used`}
                  value={
                    window.limit
                      ? Math.min(100, (window.used / window.limit) * 100)
                      : 0
                  }
                />
              </dd>
              <dd className="text-muted-foreground">
                {window.critical_used.toLocaleString()} for account emails ·{" "}
                {window.reserved.toLocaleString()} kept free for them
              </dd>
            </div>
          )
        })}
      </dl>
      <dl className="grid grid-cols-2 gap-3 px-4 py-4 text-sm @lg:grid-cols-5 @lg:px-5">
        {Object.entries({
          PENDING: "Waiting",
          PROCESSING: "Sending",
          SENT: "Sent",
          FAILED: "Failed",
          CANCELLED: "Cancelled",
        }).map(([status, label]) => (
          <div key={status} className="rounded-lg bg-muted/50 px-3 py-2.5">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="text-lg font-semibold tabular-nums">
              {(quota.counts[status] ?? 0).toLocaleString()}
            </dd>
          </div>
        ))}
      </dl>
      <SettingsFacts
        items={[
          { label: "Last email sent", value: time(quota.last_accepted_at) },
          {
            label: "Oldest account email waiting",
            value: quota.oldest_ready_critical_at
              ? time(quota.oldest_ready_critical_at)
              : "None waiting",
          },
        ]}
      />
      <SettingsNote>
        <p>
          These numbers count only what VMIS sends. Your mail provider, such as
          Google Workspace, also has its own limits.
        </p>
      </SettingsNote>
    </>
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
      toast.success("Default email settings restored")
    },
  })
  const busy = saving || reset.isPending || reloading
  const fields = [...quotaFields, ...accountFields, ...deliveryFields]

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = new FormData(event.currentTarget)
    const values = Object.fromEntries(
      fields.map(({ key }) => [key, Number(form.get(key))])
    ) as Pick<EmailOptions, NumberField["key"]>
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

  function numberRows(list: NumberField[]) {
    return list.map(({ key, label, description, unit, min, max }) => (
      <SettingRow key={key} id={key} label={label} description={description}>
        <UnitInput
          id={key}
          name={key}
          type="number"
          inputMode="numeric"
          unit={unit}
          step={1}
          min={min}
          max={max}
          defaultValue={defaults[key]}
          disabled={busy}
          aria-describedby={settingHelpId(key)}
          required
        />
      </SettingRow>
    ))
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
      <SettingsTab value="sender">
        <SettingsSection
          title="Sender"
          icon={AtSign}
          description="What people see when they receive an email from VMIS."
        >
          <SettingSwitch
            id="email-enabled"
            label="Enable outbound email"
            description={
              enabled
                ? "VMIS sends verification codes, invitations, reminders and other emails."
                : "VMIS sends no email. New users cannot receive verification codes or invitations."
            }
            checked={enabled}
            disabled={busy}
            onCheckedChange={setEnabled}
          />
          <SettingRow
            id="email_from_name"
            label="Sender name"
            description="The name shown in the inbox."
          >
            <Input
              id="email_from_name"
              name="email_from_name"
              defaultValue={defaults.email_from_name}
              maxLength={100}
              disabled={busy}
              aria-describedby={settingHelpId("email_from_name")}
              required
            />
          </SettingRow>
          <SettingRow
            id="email_from_address"
            label="From address"
            description="The address emails are sent from. Your mail server must allow it."
          >
            <Input
              id="email_from_address"
              name="email_from_address"
              type="email"
              defaultValue={defaults.email_from_address ?? ""}
              disabled={busy}
              aria-describedby={settingHelpId("email_from_address")}
              required={enabled}
            />
          </SettingRow>
          <SettingRow
            id="email_reply_to_address"
            label="Reply-to address"
            description="Where replies go. Leave blank to use the From address."
          >
            <Input
              id="email_reply_to_address"
              name="email_reply_to_address"
              type="email"
              defaultValue={defaults.email_reply_to_address ?? ""}
              disabled={busy}
              aria-describedby={settingHelpId("email_reply_to_address")}
            />
          </SettingRow>
        </SettingsSection>

        <SettingsSection
          title="Mail server"
          icon={Server}
          description="The SMTP server that delivers the emails. Your email provider can give you these details."
        >
          <SettingSelect
            id="email_smtp_host"
            label="SMTP server"
            description="Only servers approved for this VMIS installation are listed."
            value={host}
            options={[...new Set([...allowed_smtp_hosts, host])].map(
              (value) => ({
                value,
                label: value,
              })
            )}
            disabled={busy}
            onChange={(value) => {
              setHost(value)
              if (value !== "smtp-relay.gmail.com") setAuth("PASSWORD")
            }}
          />
          <SettingSelect
            id="email_smtp_security"
            label="Encryption"
            description="How the connection is protected. The usual port is filled in when you change this."
            value={security}
            options={[
              { value: "STARTTLS", label: "STARTTLS" },
              { value: "TLS", label: "Implicit TLS" },
            ]}
            disabled={busy}
            onChange={setSecurity}
          />
          <SettingRow
            id="email_smtp_port"
            label="SMTP port"
            description="Usually 587 for STARTTLS or 465 for Implicit TLS."
          >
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
              disabled={busy}
              aria-describedby={settingHelpId("email_smtp_port")}
              required
            />
          </SettingRow>
          <SettingSelect
            id="email_smtp_auth"
            label="Authentication"
            description={
              auth === "PASSWORD"
                ? "VMIS signs in to the mail server with a username and password."
                : "Google Workspace recognizes the VMIS server by its IP address, so no password is needed."
            }
            value={auth}
            options={[
              { value: "PASSWORD", label: "SMTP password" },
              { value: "IP_RELAY", label: "Google Workspace IP relay" },
            ]}
            disabled={busy}
            onChange={(value) => {
              setAuth(value)
              if (value === "IP_RELAY") {
                setHost("smtp-relay.gmail.com")
                setSecurity("STARTTLS")
              }
            }}
          />
          {auth === "PASSWORD" && (
            <>
              <SettingRow
                id="email_smtp_username"
                label="SMTP username"
                description="Usually the full email address of the sending account."
              >
                <Input
                  id="email_smtp_username"
                  name="email_smtp_username"
                  type="email"
                  defaultValue={defaults.email_smtp_username ?? ""}
                  disabled={busy}
                  aria-describedby={settingHelpId("email_smtp_username")}
                  required={enabled}
                />
              </SettingRow>
              <SettingRow
                id="smtp_password"
                label="New SMTP password"
                description={
                  !can_store_password
                    ? "A password cannot be saved here until the server has an encryption key. Ask whoever runs the VMIS server."
                    : password_source === "saved"
                      ? "A password is saved and encrypted. Leave this blank to keep it."
                      : password_source === "environment"
                        ? "Using the password set on the server. Enter a new one to replace it."
                        : "The password for the SMTP username."
                }
              >
                <Input
                  id="smtp_password"
                  name="smtp_password"
                  type="password"
                  autoComplete="new-password"
                  maxLength={512}
                  disabled={busy || !can_store_password}
                  aria-describedby={settingHelpId("smtp_password")}
                />
              </SettingRow>
              {password_source === "saved" && (
                <SettingSwitch
                  id="use_environment_password"
                  name="use_environment_password"
                  label="Use the server's password instead"
                  description="Removes the password saved here and uses the one set on the VMIS server."
                  disabled={busy}
                />
              )}
            </>
          )}
        </SettingsSection>

        {source === "saved" && (
          <SettingsSection
            title="Default settings"
            icon={RotateCcw}
            description="Go back to the email settings that came with this VMIS installation."
          >
            <div className="flex flex-col items-start gap-3 px-4 py-4 @lg:flex-row @lg:items-center @lg:justify-between @lg:gap-8 @lg:px-5">
              <p className="max-w-[62ch] text-sm text-muted-foreground">
                This removes everything saved under Sender and Limits, including
                the SMTP password.
              </p>
              <Button
                type="button"
                variant="outline"
                className="shrink-0"
                disabled={busy}
                onClick={() => setIsResetting(true)}
              >
                Restore default settings
              </Button>
            </div>
          </SettingsSection>
        )}
      </SettingsTab>

      <SettingsTab value="limits">
        <SettingsSection
          title="Sending limits"
          icon={Gauge}
          description="Stops VMIS from sending more than your mail provider allows."
        >
          {numberRows(quotaFields)}
        </SettingsSection>

        <SettingsSection
          title="Account emails"
          icon={KeyRound}
          description="Verification codes, invitations and password recovery. Keep room for these so that a busy day never holds them up."
        >
          {numberRows(accountFields)}
        </SettingsSection>

        <SettingsSection
          title="Retries and timing"
          icon={Timer}
          description="Advanced settings. The defaults suit most installations."
        >
          {numberRows(deliveryFields)}
        </SettingsSection>
      </SettingsTab>

      {saveError != null && (
        <SettingsError
          message={managementError(saveError)}
          disabled={busy}
          onReload={
            saveError instanceof ApiError && saveError.status === 409
              ? async () => {
                  setReloading(true)
                  try {
                    await onReload()
                  } catch (error) {
                    toast.error(managementError(error))
                  } finally {
                    setReloading(false)
                  }
                }
              : undefined
          }
        />
      )}
      <FormActions
        changes={{ dirty, discard: onDiscard }}
        pending={saving}
        disabled={busy}
        submitLabel="Save email settings"
      />
      {isResetting && (
        <ReviewConfirmation
          title="Restore default settings?"
          description="Everything saved under Sender and Limits is removed, including the SMTP password. VMIS will use the settings that came with this installation."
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
