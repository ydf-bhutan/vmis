"use client"

import { useState } from "react"
import Image from "next/image"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Settings2 } from "lucide-react"
import { toast } from "sonner"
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
import { Switch } from "@/components/ui/switch"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { QueryState } from "@/features/locations/components/management-controls"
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
    access:
      "Requires Use Vimo platform guidance. Each guide is also filtered by the permissions for its workflow.",
  },
  {
    key: "personal",
    label: "Personal assistance",
    access:
      "Requires Use Vimo personal assistance. Vimo reads only the user's own events, service hours, certificates, notifications, announcements and resources, each with its usual permission.",
  },
  {
    key: "coordination",
    label: "Event coordination",
    access:
      "Requires Use Vimo event coordination and permission to read events. Vimo summarizes only events the user manages or reviews; written feedback is summarized only by a local model.",
  },
  {
    key: "reporting",
    label: "Reporting",
    access:
      "Requires Use Vimo reporting and report access. Vimo reads only the evidence within the user's reporting scope.",
  },
  {
    key: "actions",
    label: "Confirmed changes",
    access:
      "Requires Confirm changes proposed by Vimo and the permission for each change. Vimo only proposes; nothing changes until the user confirms, and access is checked again then.",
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

export function AssistantSettingsPage() {
  const router = useRouter()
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
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        title="Vimo settings"
        icon={Settings2}
        description="Manage Vimo's availability, provider, and access."
        onClose={() => router.push("/dashboard")}
      >
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        >
          {query.data && (
            <SettingsEditor
              key={`${query.data.version}-${user.data?.id}`}
              initial={query.data}
            />
          )}
        </QueryState>
      </CatalogEditorSection>
    </main>
  )
}

function SettingsEditor({ initial }: { initial: Settings }) {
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
  const canEdit = access.can("assistant.settings.update")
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
  return (
    <form
      className="space-y-7"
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
      <fieldset
        disabled={!canEdit || mutation.isPending}
        className="min-w-0 space-y-6 disabled:opacity-60"
      >
        <div className="flex items-start justify-between gap-4 rounded-xl border bg-card p-4 sm:p-5">
          <div>
            <Label htmlFor="assistant-enabled">Enable Vimo chat</Label>
            <p className="mt-1 text-sm text-muted-foreground">
              Allow signed-in users to chat using the selected provider.
            </p>
          </div>
          <Switch
            id="assistant-enabled"
            checked={values.enabled}
            onCheckedChange={(enabled) => setValues({ ...values, enabled })}
          />
        </div>
        <div className="min-w-0 space-y-2 rounded-xl border bg-card p-4 sm:p-5">
          <Label htmlFor="assistant-provider">Configure provider</Label>
          <p className="text-sm text-muted-foreground">
            Active provider:{" "}
            {
              providers.find((provider) => provider.value === values.provider)
                ?.label
            }
          </p>
          <div className="min-w-0">
            <Select
              value={editing}
              items={[...providers]}
              onValueChange={(provider) => {
                if (!provider || provider === editing) return
                const next = provider as Provider
                setEditing(next)
                setEditModel(
                  values.providers?.find((item) => item.provider === next)
                    ?.model ?? ""
                )
                setApiKey("")
                setRemoveKey(false)
              }}
            >
              <SelectTrigger id="assistant-provider" className="w-full min-w-0">
                {editing !== "compatible" && (
                  <Image
                    src={`/provider-logos/${editing}.svg`}
                    alt=""
                    width={18}
                    height={18}
                    className="shrink-0"
                    unoptimized
                  />
                )}
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {providers.map((provider) => (
                  <SelectItem key={provider.value} value={provider.value}>
                    <span className="flex items-center gap-2">
                      {provider.value !== "compatible" && (
                        <Image
                          src={`/provider-logos/${provider.value}.svg`}
                          alt=""
                          width={18}
                          height={18}
                          unoptimized
                        />
                      )}
                      {provider.label}
                    </span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <div className="min-w-0 space-y-2 rounded-xl border bg-card p-4 sm:p-5">
          <Label htmlFor="assistant-model">Model</Label>
          <Input
            id="assistant-model"
            value={editModel}
            maxLength={120}
            required
            onChange={(event) => setEditModel(event.target.value)}
            placeholder="Enter the provider's model name"
          />
          <p className="text-sm text-muted-foreground">
            Enter a model available to your provider account.
          </p>
        </div>
        {editing !== "ollama" && (
          <div className="min-w-0 space-y-2 rounded-xl border bg-card p-4 sm:p-5">
            <Label htmlFor="assistant-api-key">API key</Label>
            <Input
              id="assistant-api-key"
              type="password"
              autoComplete="new-password"
              maxLength={2048}
              value={apiKey}
              disabled={removeKey}
              onChange={(event) => setApiKey(event.target.value)}
              placeholder="Enter an API key"
            />
            <p className="text-sm text-muted-foreground">
              {values.providers?.find((item) => item.provider === editing)
                ?.api_key_configured
                ? "A key is configured. Leave this blank to keep it."
                : "Enter a key for this provider. Saved keys are never shown again."}
            </p>
            {values.providers?.find((item) => item.provider === editing)
              ?.api_key_saved && (
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setApiKey("")
                  setRemoveKey(!removeKey)
                }}
              >
                {removeKey ? "Keep saved key" : "Remove saved key"}
              </Button>
            )}
            {removeKey && (
              <p className="text-sm text-muted-foreground">
                The saved key will be removed when you save.
              </p>
            )}
          </div>
        )}
        {editing === "compatible" && (
          <p className="text-sm text-muted-foreground">
            The server operator configures the compatible provider endpoint.
          </p>
        )}
      </fieldset>
      <section aria-labelledby="vimo-usage-limits" className="space-y-4">
        <h2 id="vimo-usage-limits" className="text-base font-semibold">
          Usage limits
        </h2>
        <fieldset
          disabled={!canEdit || mutation.isPending}
          className="grid gap-4 sm:grid-cols-2"
        >
          <div className="min-w-0 space-y-2 rounded-xl border bg-card p-4 sm:p-5">
            <Label htmlFor="vimo-daily-limit">Daily requests per user</Label>
            <Input
              id="vimo-daily-limit"
              type="number"
              min={1}
              max={10000}
              step={1}
              value={dailyLimit}
              onChange={(event) => setDailyLimit(event.target.value)}
              aria-describedby="vimo-daily-limit-help"
            />
            <p
              id="vimo-daily-limit-help"
              className="text-sm text-muted-foreground"
            >
              Resets at midnight Bhutan time. Leave blank for unlimited daily
              requests.
            </p>
          </div>
          <div className="min-w-0 space-y-2 rounded-xl border bg-card p-4 sm:p-5">
            <Label htmlFor="vimo-monthly-budget">
              Monthly inference budget (USD)
            </Label>
            <Input
              id="vimo-monthly-budget"
              type="number"
              min={0}
              max={1000000}
              step="0.01"
              value={monthlyBudget}
              onChange={(event) => setMonthlyBudget(event.target.value)}
              aria-describedby="vimo-monthly-budget-help"
            />
            <p
              id="vimo-monthly-budget-help"
              className="text-sm text-muted-foreground"
            >
              Leave blank for no spending ceiling. Set 0 to pause paid
              inference.
            </p>
          </div>
        </fieldset>
        {initial.daily_resets_at && (
          <p className="text-sm text-muted-foreground">
            Your requests today: {initial.daily_requests_used}.
          </p>
        )}
        {initial.monthly_resets_at && (
          <p className="text-sm text-muted-foreground">
            Recorded this month, including pending reservations{" "}
            {new Intl.NumberFormat("en-US", {
              style: "currency",
              currency: "USD",
              maximumFractionDigits: 6,
            }).format(initial.monthly_committed_micros / 1_000_000)}
            . Resets at midnight Bhutan time on{" "}
            {new Intl.DateTimeFormat("en-GB", {
              dateStyle: "medium",
              timeZone: "Asia/Thimphu",
            }).format(new Date(initial.monthly_resets_at))}
            .
          </p>
        )}
      </section>
      <section aria-labelledby="vimo-capabilities" className="space-y-4">
        <div className="space-y-1">
          <h2 id="vimo-capabilities" className="text-base font-semibold">
            Capability access
          </h2>
          <p className="text-sm text-muted-foreground">
            These switches apply system-wide. Roles, permissions, and
            assignments determine who can use each enabled capability.
          </p>
        </div>
        <fieldset
          disabled={!canEdit || mutation.isPending}
          className="min-w-0 space-y-4 disabled:opacity-60"
        >
          <legend className="sr-only">System-wide Vimo capabilities</legend>
          {capabilities.map(({ key, label, access: description }) => (
            <div
              key={key}
              className="flex items-start justify-between gap-4 rounded-xl border bg-card p-4 sm:p-5"
            >
              <div className="min-w-0 space-y-1">
                <Label htmlFor={`vimo-capability-${key}`}>{label}</Label>
                <p
                  id={`vimo-capability-${key}-access`}
                  className="text-sm text-muted-foreground"
                >
                  {description}
                </p>
              </div>
              <Switch
                id={`vimo-capability-${key}`}
                className="shrink-0"
                aria-describedby={`vimo-capability-${key}-access`}
                checked={values.capabilities?.[key] ?? true}
                onCheckedChange={(enabled) =>
                  setValues((current) => ({
                    ...current,
                    capabilities: { ...current.capabilities, [key]: enabled },
                  }))
                }
              />
            </div>
          ))}
        </fieldset>
        {access.can("roles.read") && (
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/dashboard/roles-permissions" />}
          >
            Manage roles and permissions
          </Button>
        )}
      </section>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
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
    </form>
  )
}
