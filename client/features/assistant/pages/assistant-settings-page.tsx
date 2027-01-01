"use client"

import { useState } from "react"
import Image from "next/image"
import Link from "next/link"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Gauge, Cpu, Power, ToggleRight } from "lucide-react"
import { VimoMark } from "@/features/assistant/components/vimo-mark"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { Input } from "@/components/ui/input"
import { Progress } from "@/components/ui/progress"
import {
  settingHelpId,
  SettingRow,
  SettingSelect,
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
import { managementError } from "@/features/management/lib/workflow"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

const endpoint = "/api/v1/admin/assistant-settings"
const providers = [
  { value: "openai", label: "OpenAI" },
  { value: "anthropic", label: "Anthropic" },
  { value: "gemini", label: "Google Gemini" },
  { value: "ollama", label: "Ollama" },
  { value: "openrouter", label: "OpenRouter" },
  { value: "groq", label: "Groq" },
  { value: "compatible", label: "OpenAI-compatible" },
] as const
type Provider = (typeof providers)[number]["value"]
const capabilities = [
  {
    key: "guidance",
    label: "Platform guidance",
    description:
      "Explains how to do things in VMIS. People see only guides for work their role allows. Needs the “Use Vimo” permission.",
  },
  {
    key: "personal",
    label: "Personal assistance",
    description:
      "Answers questions about the person's own events, service hours, certificates, notifications, announcements and resources. Needs “Use Vimo”.",
  },
  {
    key: "coordination",
    label: "Event coordination",
    description:
      "Summarizes events the person manages or reviews. Written feedback is summarized only by a local model. Needs “Use Vimo for staff work” and permission to view events.",
  },
  {
    key: "reporting",
    label: "Reporting",
    description:
      "Answers questions using reports the person can already open. Needs “Use Vimo for staff work” and report access.",
  },
  {
    key: "actions",
    label: "Confirmed changes",
    description:
      "Prepares changes for the person to confirm. Nothing changes until they do, and their access is checked again. Needs “Use Vimo” and the permission for each change.",
  },
] as const
type Capability = (typeof capabilities)[number]["key"]

type Settings = {
  daily_request_limit: number | null
  daily_requests_used: number
  daily_resets_at: string
  monthly_budget_cents: number | null
  monthly_committed_micros: number
  monthly_resets_at: string
  capabilities: Record<Capability, boolean>
  version: number
  provider: Provider
  model: string
  enabled: boolean
  configured: boolean
  api_key_configured: boolean
  api_key_saved: boolean
  updated_at: string | null
  providers: {
    provider: Provider
    model: string | null
    api_key_configured: boolean
    api_key_saved: boolean
  }[]
}

const tabs = [
  { value: "general", label: "General" },
  { value: "limits", label: "Usage limits" },
  { value: "abilities", label: "Abilities" },
]

export function AssistantSettingsPage() {
  const canEdit = usePermissions().can("assistant.settings.update")
  const user = useCurrentUser()
  const query = useQuery({
    queryKey: ["assistant-settings", user.data?.id],
    enabled: Boolean(user.data?.id),
    queryFn: async ({ signal }) =>
      (
        await authenticatedApiRequest<ApiResponse<Settings>>(endpoint, {
          signal,
        })
      ).data,
    retry: false,
    refetchOnWindowFocus: false,
  })
  return (
    <SettingsPage
      title="Vimo settings"
      icon={VimoMark}
      description="Vimo is the AI assistant in VMIS. Turn it on or off, choose the AI service behind it, and limit what it can do and spend."
      viewOnly={Boolean(query.data) && !canEdit}
    >
      <SettingsTabs label="Vimo settings" tabs={tabs}>
        <QueryState
          loading={query.isPending}
          error={query.data ? undefined : query.error}
          retry={() => void query.refetch()}
        >
          {query.data && (
            <SettingsEditor
              key={`${query.data.version}-${user.data?.id}`}
              initial={query.data}
              canEdit={canEdit}
            />
          )}
        </QueryState>
      </SettingsTabs>
    </SettingsPage>
  )
}

function ProviderLogo({ provider }: { provider: Provider }) {
  if (provider === "compatible") return null
  return (
    <Image
      src={`/provider-logos/${provider}.svg`}
      alt=""
      width={18}
      height={18}
      className="shrink-0"
      unoptimized
    />
  )
}

function dollars(value: number, digits = 2) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: digits,
  }).format(value)
}

function SettingsEditor({
  initial,
  canEdit,
}: {
  initial: Settings
  canEdit: boolean
}) {
  const access = usePermissions()
  const client = useQueryClient()
  const [values, setValues] = useState(initial)
  const [editing, setEditing] = useState<Provider>(initial.provider)
  const [editModel, setEditModel] = useState(initial.model)
  const [apiKey, setApiKey] = useState("")
  const [removeKey, setRemoveKey] = useState(false)
  const [error, setError] = useState("")
  const [dailyLimit, setDailyLimit] = useState(
    String(initial.daily_request_limit ?? "")
  )
  const [monthlyBudget, setMonthlyBudget] = useState(
    initial.monthly_budget_cents == null
      ? ""
      : (initial.monthly_budget_cents / 100).toFixed(2)
  )
  const changes = useFormChanges(
    {
      values,
      editing,
      editModel,
      apiKey,
      removeKey,
      dailyLimit,
      monthlyBudget,
    },
    (next) => {
      setValues(next.values)
      setEditing(next.editing)
      setEditModel(next.editModel)
      setApiKey(next.apiKey)
      setRemoveKey(next.removeKey)
      setDailyLimit(next.dailyLimit)
      setMonthlyBudget(next.monthlyBudget)
      setError("")
    }
  )
  const mutation = useMutation({
    mutationFn: async (activate: boolean) =>
      (
        await authenticatedApiRequest<ApiResponse<Settings>>(endpoint, {
          method: "PUT",
          body: JSON.stringify({
            version: values.version,
            provider: values.provider,
            model: values.model.trim(),
            enabled: values.enabled,
            daily_request_limit: dailyLimit === "" ? null : Number(dailyLimit),
            monthly_budget_cents:
              monthlyBudget === ""
                ? null
                : Math.round(Number(monthlyBudget) * 100),
            capabilities: values.capabilities,
            edit_provider: editing,
            edit_model: editModel.trim(),
            activate,
            ...(apiKey ? { api_key: apiKey } : {}),
            ...(removeKey ? { clear_api_key: true } : {}),
          }),
        })
      ).data,
    onSuccess: async (saved) => {
      setValues(saved)
      setApiKey("")
      setRemoveKey(false)
      changes.markSaved({
        values: saved,
        editing,
        editModel,
        apiKey: "",
        removeKey: false,
        dailyLimit,
        monthlyBudget,
      })
      toast.success("Vimo settings saved.")
      await client.invalidateQueries({ queryKey: ["assistant-settings"] })
    },
  })
  const disabled = !canEdit || mutation.isPending
  const saved = values.providers?.find((item) => item.provider === editing)
  const activeLabel = providers.find(
    (provider) => provider.value === values.provider
  )?.label
  const editingLabel = providers.find(
    (provider) => provider.value === editing
  )?.label
  const spent = initial.monthly_committed_micros / 1_000_000
  const budget = (initial.monthly_budget_cents ?? 0) / 100
  return (
    <form
      className="space-y-6"
      onSubmit={async (event) => {
        event.preventDefault()
        if (!canEdit || mutation.isPending) return
        setError("")
        if (!/^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,119}$/.test(editModel.trim())) {
          setError("Enter a valid model name.")
          return
        }
        try {
          const submitter = (event.nativeEvent as SubmitEvent)
            .submitter as HTMLButtonElement | null
          await mutation.mutateAsync(submitter?.value === "activate")
        } catch (cause) {
          setError(managementError(cause))
        }
      }}
    >
      <SettingsTab value="general">
        <SettingsSection
          title="Availability"
          icon={Power}
          description="Turn the assistant on or off for the whole platform."
        >
          <SettingSwitch
            id="assistant-enabled"
            label="Enable Vimo chat"
            description={
              values.enabled
                ? "Signed-in people with permission can chat with Vimo."
                : "Vimo is off. Nobody can start a chat."
            }
            checked={values.enabled}
            disabled={disabled}
            onCheckedChange={(enabled) => setValues({ ...values, enabled })}
          />
        </SettingsSection>

        <SettingsSection
          title="AI provider"
          icon={Cpu}
          description={<>Active provider: {activeLabel}</>}
        >
          <SettingSelect
            id="assistant-provider"
            label="Configure provider"
            description="The company or server that runs the AI model. You can set up several and switch between them."
            value={editing}
            options={providers.map((provider) => ({
              ...provider,
              icon: <ProviderLogo provider={provider.value} />,
            }))}
            icon={<ProviderLogo provider={editing} />}
            disabled={disabled}
            onChange={(next) => {
              if (next === editing) return
              setEditing(next)
              setEditModel(
                values.providers?.find((item) => item.provider === next)
                  ?.model ?? ""
              )
              setApiKey("")
              setRemoveKey(false)
            }}
          />
          <SettingRow
            id="assistant-model"
            label="Model"
            description="The exact model name from your provider account."
          >
            <Input
              id="assistant-model"
              value={editModel}
              maxLength={120}
              required
              disabled={disabled}
              aria-describedby={settingHelpId("assistant-model")}
              onChange={(event) => setEditModel(event.target.value)}
              placeholder="Enter the model name"
            />
          </SettingRow>
          {editing !== "ollama" && (
            <SettingRow
              id="assistant-api-key"
              label="API key"
              description={
                removeKey
                  ? "The saved key will be removed when you save."
                  : saved?.api_key_configured
                    ? "A key is already set up. Leave this blank to keep it."
                    : "The secret key from your provider account. It is never shown again after you save it."
              }
            >
              <div className="space-y-2">
                <Input
                  id="assistant-api-key"
                  type="password"
                  autoComplete="new-password"
                  maxLength={2048}
                  value={apiKey}
                  disabled={disabled || removeKey}
                  aria-describedby={settingHelpId("assistant-api-key")}
                  onChange={(event) => setApiKey(event.target.value)}
                  placeholder={
                    saved?.api_key_configured
                      ? "Enter a new key"
                      : "Enter a key"
                  }
                />
                {saved?.api_key_saved && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={disabled}
                    onClick={() => {
                      setApiKey("")
                      setRemoveKey(!removeKey)
                    }}
                  >
                    {removeKey ? "Keep saved key" : "Remove saved key"}
                  </Button>
                )}
              </div>
            </SettingRow>
          )}
          {editing === "compatible" && (
            <SettingsNote>
              <p>
                The address of an OpenAI-compatible service is set by whoever
                runs the VMIS server.
              </p>
            </SettingsNote>
          )}
          {editing !== values.provider && (
            <SettingsNote>
              <p>
                You are setting up {editingLabel}. Vimo keeps using{" "}
                {activeLabel} until you choose “Save and use this provider”.
              </p>
            </SettingsNote>
          )}
        </SettingsSection>
      </SettingsTab>

      <SettingsTab value="limits">
        <SettingsSection
          title="Usage limits"
          icon={Gauge}
          description="Keep use and cost under control. Leave a limit blank to remove it."
        >
          <SettingRow
            id="vimo-daily-limit"
            label="Daily requests per user"
            description="How many messages each person can send in a day. Resets at midnight Bhutan time."
          >
            <UnitInput
              id="vimo-daily-limit"
              type="number"
              unit="requests"
              min={1}
              max={10000}
              step={1}
              placeholder="No limit"
              value={dailyLimit}
              disabled={disabled}
              onChange={(event) => setDailyLimit(event.target.value)}
              aria-describedby={settingHelpId("vimo-daily-limit")}
            />
          </SettingRow>
          <SettingRow
            id="vimo-monthly-budget"
            label="Monthly budget"
            description="The most VMIS can spend on AI in a month, for everyone together. Enter 0 to pause paid use."
          >
            <UnitInput
              id="vimo-monthly-budget"
              type="number"
              unit="USD"
              min={0}
              max={1000000}
              step="0.01"
              placeholder="No limit"
              value={monthlyBudget}
              disabled={disabled}
              onChange={(event) => setMonthlyBudget(event.target.value)}
              aria-describedby={settingHelpId("vimo-monthly-budget")}
            />
          </SettingRow>
          {(initial.daily_resets_at || initial.monthly_resets_at) && (
            <div className="grid gap-x-8 gap-y-5 px-4 py-4 text-sm @lg:grid-cols-2 @lg:px-5">
              {initial.daily_resets_at && (
                <div className="space-y-1">
                  <p className="text-muted-foreground">Your requests today</p>
                  <p className="font-medium tabular-nums">
                    {initial.daily_requests_used.toLocaleString()}
                    {initial.daily_request_limit != null &&
                      ` of ${initial.daily_request_limit.toLocaleString()}`}
                  </p>
                </div>
              )}
              {initial.monthly_resets_at && (
                <div className="space-y-1">
                  <p className="text-muted-foreground">Spent this month</p>
                  <p className="font-medium tabular-nums">
                    {dollars(spent, 6)}
                    {budget > 0 && ` of ${dollars(budget)}`}
                  </p>
                  {budget > 0 && (
                    <Progress
                      aria-label="Monthly budget used"
                      value={Math.min(100, (spent / budget) * 100)}
                      className="py-1"
                    />
                  )}
                  <p className="text-muted-foreground">
                    Includes requests still in progress. Resets on{" "}
                    {new Intl.DateTimeFormat("en-GB", {
                      dateStyle: "medium",
                      timeZone: "Asia/Thimphu",
                    }).format(new Date(initial.monthly_resets_at))}
                    , Bhutan time.
                  </p>
                </div>
              )}
            </div>
          )}
        </SettingsSection>
      </SettingsTab>

      <SettingsTab value="abilities">
        <SettingsSection
          title="What Vimo can do"
          icon={ToggleRight}
          description="Turning one off removes it for everyone. When it is on, each person still needs the right permission."
          action={
            access.can("roles.read") && (
              <Button
                variant="outline"
                size="sm"
                nativeButton={false}
                render={<Link href="/dashboard/roles-permissions" />}
              >
                Manage permissions
              </Button>
            )
          }
        >
          {capabilities.map(({ key, label, description }) => (
            <SettingSwitch
              key={key}
              id={`vimo-capability-${key}`}
              label={label}
              description={description}
              checked={values.capabilities?.[key] ?? true}
              disabled={disabled}
              onCheckedChange={(enabled) =>
                setValues((current) => ({
                  ...current,
                  capabilities: { ...current.capabilities, [key]: enabled },
                }))
              }
            />
          ))}
        </SettingsSection>
      </SettingsTab>

      {error && <SettingsError message={error} />}
      {canEdit && (
        <FormActions
          changes={changes}
          pending={mutation.isPending}
          submitLabel="Save settings"
          submitValue={editing === values.provider ? "activate" : "save"}
          secondary={
            editing !== values.provider && (
              <Button
                type="submit"
                value="activate"
                variant="outline"
                disabled={mutation.isPending}
              >
                Save and use this provider
              </Button>
            )
          }
        />
      )}
    </form>
  )
}
